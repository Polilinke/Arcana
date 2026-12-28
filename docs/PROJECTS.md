# Arcana project workspaces

Project workspaces provide a local organisational boundary around a body of work.

## Stored project data
Each project stores a name, description, project-specific instructions, colour, timestamps and references to resources. Data lives in `projects.db` under Arcana's data directory.

Supported reference types:
- Conversations
- Knowledge documents
- Notes
- Tasks
- Browser research
- URLs

A reference stores only its type, identifier and optional label. It does not duplicate source content or grant new access to the underlying resource.

## Context and privacy
The `GET /projects/{id}/context` endpoint returns project metadata, instructions and resource references. It does not automatically retrieve linked document text, conversation history or global memories. Callers must explicitly select a project and separately request the source resource through its existing permission-aware service.

Project metadata and links stay local in Arcana. If a selected project is planned with a cloud-enabled policy, its description, instructions and resource-reference metadata may be sent to the configured AI provider. Linked source contents are not loaded by this feature.

The context response includes `context_policy=project_only_unless_user_explicitly_shares`. When a project is selected in the Planner, task planning uses that project description, instructions and resource references instead of global memories. Linked resource contents are not silently loaded; the planner is told they are references only. Chat is not yet project-scoped. Project-selected tasks persist the resulting project context with their plan so the execution engine uses the same scoped context.

## API
- `GET /projects` — list projects and linked references.
- `POST /projects` — create a project.
- `GET /projects/{id}` — read one project.
- `PATCH /projects/{id}` — update project details.
- `DELETE /projects/{id}` — delete the project and its references; source resources remain untouched.
- `POST /projects/{id}/resources` — link a supported resource.
- `DELETE /projects/{id}/resources/{resource_id}` — unlink a reference.
- `GET /projects/{id}/context` — preview the explicit project context.

All request fields are bounded and validated. SQL values are parameterised; project IDs are opaque UUIDs.
