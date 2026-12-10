# Security and safe use

GhostBug 1.0 is a local/CI portfolio tool for explicitly configured bounded expressions. Do not expose the dashboard to the internet or use it as an untrusted multi-tenant execution service. It binds to loopback, restricts Host/Origin, limits request sizes and uses a restricted interpreter instead of executing arbitrary source. These measures are not a sandbox certification or a full security audit.

Keep reference logic and result files private when they contain proprietary information. The reports can include concrete input values. There is no external AI service, telemetry or paid API required. CI runs on the infrastructure configured by the repository owner.

Report vulnerabilities privately through a suitable private channel to the repository owner; avoid public disclosure of sensitive inputs. No formal security response SLA is offered.

Known limitations: bounded arithmetic differs from CLR arithmetic; the reference must be correct; arbitrary code, loops, methods with side effects and full project scanning are not supported. A clean bounded test run is not proof of correctness.
