"""Primary/fallback routing with local health and approximate usage counters."""
from __future__ import annotations
import time
from datetime import datetime, timezone
from typing import Iterator

class ProviderRouter:
    def __init__(self, primary, fallback=None) -> None:
        self.primary=primary; self.fallback=fallback
        self.primary_name=getattr(primary,"provider_name",type(primary).__name__.replace("Provider","").lower())
        self.fallback_name=(getattr(fallback,"provider_name",type(fallback).__name__.replace("Provider","").lower()) if fallback else None)
        self.models={self.primary_name:getattr(primary,"model_name","")}
        if fallback:self.models[self.fallback_name]=getattr(fallback,"model_name","")
        self.cooldown_seconds=30
        self._cooldown_until=0.0
        self._metrics={name:{"requests":0,"failures":0,"estimated_input_tokens":0,"last_error":None,"last_success":None}
                       for name in (self.primary_name,self.fallback_name) if name}
    @property
    def response_style(self)->str:return getattr(self.primary,"response_style","Balanced")
    @response_style.setter
    def response_style(self,value:str)->None:
        self.primary.response_style=value
        if self.fallback is not None:self.fallback.response_style=value
    @staticmethod
    def _estimate_tokens(message,history,memories):
        chars=len(message)+sum(len(text) for _,text in history)+sum(len(getattr(m,"content","")) for m in memories)
        return max(1,chars//4)
    def _record(self,name,message,history,memories,error=None):
        item=self._metrics.setdefault(name,{"requests":0,"failures":0,"estimated_input_tokens":0,"last_error":None,"last_success":None})
        item["requests"]+=1;item["estimated_input_tokens"]+=self._estimate_tokens(message,history,memories)
        if error is not None:item["failures"]+=1;item["last_error"]=str(error)[:240]
        else:item["last_success"]=datetime.now(timezone.utc).isoformat();item["last_error"]=None
    def reply(self,message,history,memories)->str:
        primary_first=time.monotonic()>=self._cooldown_until or self.fallback is None
        first,second=(self.primary,self.fallback) if primary_first else (self.fallback,self.primary)
        first_name=self.primary_name if primary_first else self.fallback_name
        second_name=self.fallback_name if primary_first else self.primary_name
        try:
            result=first.reply(message,history,memories);self._record(first_name,message,history,memories);return result
        except Exception as exc:
            self._record(first_name,message,history,memories,exc)
            if primary_first:self._cooldown_until=time.monotonic()+self.cooldown_seconds
            if second is None:raise
            try:
                result=second.reply(message,history,memories);self._record(second_name,message,history,memories);return result
            except Exception as second_exc:
                self._record(second_name,message,history,memories,second_exc);raise
    def stream_reply(self,message,history,memories)->Iterator[str]:
        primary_first=time.monotonic()>=self._cooldown_until or self.fallback is None
        first,second=(self.primary,self.fallback) if primary_first else (self.fallback,self.primary)
        first_name=self.primary_name if primary_first else self.fallback_name
        second_name=self.fallback_name if primary_first else self.primary_name
        emitted=False
        try:
            for piece in first.stream_reply(message,history,memories):
                if piece:emitted=True;yield piece
            self._record(first_name,message,history,memories)
            return
        except Exception as exc:
            self._record(first_name,message,history,memories,exc)
            if primary_first:self._cooldown_until=time.monotonic()+self.cooldown_seconds
            if emitted or second is None:raise
        try:
            for piece in second.stream_reply(message,history,memories):
                if piece:yield piece
            self._record(second_name,message,history,memories)
        except Exception as exc:
            self._record(second_name,message,history,memories,exc);raise
    def status(self)->dict:
        return {"primary":type(self.primary).__name__,"primary_name":self.primary_name,
                "fallback":type(self.fallback).__name__ if self.fallback is not None else None,
                "fallback_name":self.fallback_name,"fallback_enabled":self.fallback is not None,
                "primary_cooldown":max(0,round(self._cooldown_until-time.monotonic(),1)),
                "metrics":self._metrics}
