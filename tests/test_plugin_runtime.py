import io
import json
import zipfile
import pytest

from plugins.registry import validate_package
from plugins.runtime import PluginRuntimeError, execute_actions, run_wasm


def package(manifest, module=None):
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr("manifest.json", json.dumps(manifest))
        if module is not None:
            archive.writestr("plugin.wasm", module)
    return output.getvalue()


def base_manifest(**extra):
    value = {
        "id": "test.arcana.plugin",
        "name": "Test plugin",
        "version": "1.0.0",
        "description": "Test",
        "publisher": "Arcana tests",
        "capabilities": ["tasks.read", "tasks.write"],
        "permissions": ["tasks.read"],
    }
    value.update(extra)
    return value


def test_declarative_package_remains_supported():
    manifest, wasm = validate_package(package(base_manifest()))
    assert manifest["runtime"] == "declarative"
    assert wasm is None


def test_wasi_package_requires_valid_module_header():
    with pytest.raises(ValueError, match="must include exactly one"):
        validate_package(package(base_manifest(runtime="wasi")))
    with pytest.raises(ValueError, match="WASM module is invalid"):
        validate_package(package(base_manifest(runtime="wasi"), b"not-wasm"))
    manifest, wasm = validate_package(package(base_manifest(runtime="wasi"), b"\x00asm\x01\x00\x00\x00"))
    assert manifest["runtime"] == "wasi"
    assert wasm.startswith(b"\x00asm")


def test_package_rejects_script_payloads():
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr("manifest.json", json.dumps(base_manifest()))
        archive.writestr("payload.py", "print('no')")
    with pytest.raises(ValueError, match="only a manifest"):
        validate_package(output.getvalue())


class FakeStore:
    def __init__(self):
        self.created = []

    def rows(self, sql, args=()):
        return [{"id": "todo-1", "title": "Example"}]

    def write(self, sql, args=()):
        self.created.append(args)


def test_capability_broker_blocks_ungranted_actions():
    with pytest.raises(PluginRuntimeError, match="Permission denied"):
        execute_actions(FakeStore(), {"granted_permissions": ["tasks.read"]},
                        [{"name": "tasks.create", "arguments": {"title": "Blocked"}}])


def test_capability_broker_only_runs_fixed_registered_actions():
    store = FakeStore()
    result = execute_actions(store, {"granted_permissions": ["tasks.read"]},
                             [{"name": "tasks.list", "arguments": {}}])
    assert result[0]["items"][0]["id"] == "todo-1"
    with pytest.raises(PluginRuntimeError, match="unsupported action"):
        execute_actions(store, {"granted_permissions": ["tasks.read"]},
                        [{"name": "run.shell", "arguments": {"command": "whoami"}}])


def test_runtime_reports_missing_optional_engine(tmp_path):
    module = tmp_path / "plugin.wasm"
    module.write_bytes(b"\x00asm\x01\x00\x00\x00")
    try:
        import wasmtime  # noqa: F401
    except ImportError:
        with pytest.raises(PluginRuntimeError, match="not installed"):
            run_wasm(module, {})
