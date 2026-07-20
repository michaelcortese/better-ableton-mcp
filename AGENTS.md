# Repository instructions

## MCP capability documentation

Whenever a task adds or materially changes an MCP capability, the primary agent
must assign a dedicated subagent to review and update the documentation.

An MCP capability includes any user-facing tool, resource, prompt, workflow,
Remote Script command, transport behavior, request/response field, or meaningful
change to how an existing capability behaves.

The documentation subagent must:

1. Review the implementation and identify the affected documentation.
2. Update the relevant files under `docs/`, including the tool index, feature
   guide, examples, setup guidance, or navigation when applicable.
3. Update `README.md` when the capability belongs in the project overview or
   quick-start examples.
4. Check that documented tool names, parameters, defaults, safety behavior, and
   Ableton version requirements match the implementation.
5. Report either the documentation changes made or a specific reason no
   documentation change is required.

The implementation is not complete until the documentation subagent has finished
its review. Include resulting documentation changes in the same commit or pull
request as the capability. Do not silently skip this step; if subagents are not
available, report that as a workflow blocker.

