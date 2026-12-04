# Architecture

The QML desktop uses a Python bridge for Qt properties and events. A bounded worker pool
runs blocking operations, and the telemetry sampler owns its own timer and thread.
Platform adapters isolate Windows APIs from the application. Linux is supported as a
development host for portable features.

Conversation providers return text and typed tool proposals. The registry validates
each proposal, applies permissions, requests confirmation on the desktop when needed,
and records a redacted outcome. Workflows use the same entry point. Provider output and
captured content are treated as data, with no direct shell or UI access.

SQLite stores structured state under the platform application data directory. Each
operation opens its own connection, with WAL enabled and versioned initialization.
Cloud credentials belong in the OS credential store. Audio and screen captures are
transient. Offline mode prevents cloud calls and leaves deterministic commands usable.

Voice uses a bounded in-memory capture, local transcription, and a replaceable speech
output adapter. Monitoring and scheduling continue independently of the voice and AI
providers. Stop requests are cooperative and prevent pending actions from starting.
