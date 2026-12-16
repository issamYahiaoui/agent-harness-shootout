# Changelog

## [0.14.1](https://github.com/issamYahiaoui/agent-harness-shootout/compare/v0.14.0...v0.14.1) (2026-12-16)

### Bug Fixes

* send the same requests from the Claude harness whatever the host ([218e1d0](https://github.com/issamYahiaoui/agent-harness-shootout/commit/218e1d02e3085cc849da3bd10da2407df70a0a4a))

## [0.14.0](https://github.com/issamYahiaoui/agent-harness-shootout/compare/v0.13.0...v0.14.0) (2026-12-15)

### Features

* benchmark input tokens on tasks where a harness trims its context ([6ee57fd](https://github.com/issamYahiaoui/agent-harness-shootout/commit/6ee57fd019f749ebdd13c67518429ce563bfd5e8))
* **cli:** show trimmed exchanges in the run report ([ca1e36e](https://github.com/issamYahiaoui/agent-harness-shootout/commit/ca1e36e4a41ee173c95b40f34203e0caec929fe3))
* long-context task that outgrows the baseline's context budget ([6924e2f](https://github.com/issamYahiaoui/agent-harness-shootout/commit/6924e2f28a01d12897a69581d81f9a7fb6ed477d))
* record every context trim on the run result ([59f2f7f](https://github.com/issamYahiaoui/agent-harness-shootout/commit/59f2f7f85862aaa62f1ee46ebfe8704cf971c234))

## [0.13.0](https://github.com/issamYahiaoui/agent-harness-shootout/compare/v0.12.0...v0.13.0) (2026-12-14)

### Features

* **api:** leaderboard per task with GET /leaderboard?by=task ([c9fee41](https://github.com/issamYahiaoui/agent-harness-shootout/commit/c9fee41efe73b202cb3030892048b0be45042d14))
* **web:** switch the leaderboard between harness and task views ([6e3a29c](https://github.com/issamYahiaoui/agent-harness-shootout/commit/6e3a29cc7e424ec3fef83d113488c89c6729cd6e))

## [0.12.0](https://github.com/issamYahiaoui/agent-harness-shootout/compare/v0.11.0...v0.12.0) (2026-12-11)

### Features

* record and replay model traffic through every harness with Tape ([ad5c90f](https://github.com/issamYahiaoui/agent-harness-shootout/commit/ad5c90ff42946d978aa4a8190d6ef66f890c79e6))

### Bug Fixes

* **claude-agent:** keep the host's Claude Code setup out of the CLI's prompt ([e53a928](https://github.com/issamYahiaoui/agent-harness-shootout/commit/e53a928eab0d0950677e9dae8c4d47f3705edfd5))

## [0.11.0](https://github.com/issamYahiaoui/agent-harness-shootout/compare/v0.10.0...v0.11.0) (2026-12-10)

### Features

* **cli:** export stored runs as C1 JSON Lines ([222ec5a](https://github.com/issamYahiaoui/agent-harness-shootout/commit/222ec5a6d2dbd7524bce397ccaf81d337f1e105d))

## [0.10.0](https://github.com/issamYahiaoui/agent-harness-shootout/compare/v0.9.0...v0.10.0) (2026-12-09)

### Features

* **suite:** add three recovery tasks that start with a failing tool call ([b741760](https://github.com/issamYahiaoui/agent-harness-shootout/commit/b741760484d5c845558309797a0ffe537d63953c))
* **web:** add a playground preset that recovers from a tool error ([058522f](https://github.com/issamYahiaoui/agent-harness-shootout/commit/058522f1eafc5f13f1bd27398894463f5a436734))

## [0.9.0](https://github.com/issamYahiaoui/agent-harness-shootout/compare/v0.8.0...v0.9.0) (2026-12-08)

### Features

* **dashboard:** chart time to first chunk for streamed model calls ([9bc4fb8](https://github.com/issamYahiaoui/agent-harness-shootout/commit/9bc4fb81d17ae37f7dc17bba11267db30c43eb79))
* **harness:** stream the model in the baseline and Pydantic AI harnesses ([7e9e8cd](https://github.com/issamYahiaoui/agent-harness-shootout/commit/7e9e8cda8f1499084b00513f2e9ba3bed183ddbe))
* **model:** stream model turns through ChatModel.stream ([60bc504](https://github.com/issamYahiaoui/agent-harness-shootout/commit/60bc504cefb7e9d3d7273e7fa7ba18582b370ba7))

## [0.8.0](https://github.com/issamYahiaoui/agent-harness-shootout/compare/v0.7.1...v0.8.0) (2026-12-07)

### Features

* **bench:** measure every harness with tool calls one at a time and concurrently ([97f5738](https://github.com/issamYahiaoui/agent-harness-shootout/commit/97f5738fb39b4ade24b0e8f7ad559efd4e18664e))
* **domain:** record when each tool call starts and how many overlapped ([a5b3db6](https://github.com/issamYahiaoui/agent-harness-shootout/commit/a5b3db6f95b55a1fc5a4b0a498e4fe03b8e0bf49))
* **harness:** add --parallel-tools to run the tool calls of a turn concurrently ([42fdbff](https://github.com/issamYahiaoui/agent-harness-shootout/commit/42fdbfffc3b9051cda99b02f175529f2345470a8))
* **tools:** mark read-only tools and add a tool environment with a fixed delay ([48c9798](https://github.com/issamYahiaoui/agent-harness-shootout/commit/48c97982e1aa7ceb128cd0332fc66aa07665d592))

### Bug Fixes

* **api:** charge a run's tokens before it shows as finished ([12aa4e8](https://github.com/issamYahiaoui/agent-harness-shootout/commit/12aa4e8a6c7d23ddc0afd9123484973c55cd7df9))

## [0.7.1](https://github.com/issamYahiaoui/agent-harness-shootout/compare/v0.7.0...v0.7.1) (2026-12-06)

### Bug Fixes

* take the shared stylesheet with the violet accent ([659e851](https://github.com/issamYahiaoui/agent-harness-shootout/commit/659e85148fff02857cdbb46ad4222f34683843b5))

## [0.7.0](https://github.com/issamYahiaoui/agent-harness-shootout/compare/v0.6.0...v0.7.0) (2026-12-04)

### Features

* **api:** stream live run events across replicas with Postgres LISTEN/NOTIFY ([9123bc6](https://github.com/issamYahiaoui/agent-harness-shootout/commit/9123bc65391ac462b842b84413bdc41cd0267da7))

### Bug Fixes

* **web:** update the shared stylesheet (stronger chip borders, select arrow) ([37234b3](https://github.com/issamYahiaoui/agent-harness-shootout/commit/37234b39ec1416a0d2c13fb3f0221cbc91cef570))

## [0.6.0](https://github.com/issamYahiaoui/agent-harness-shootout/compare/v0.5.0...v0.6.0) (2026-12-03)

### Features

* **web:** icon theme switch wired by the shared script ([5553d13](https://github.com/issamYahiaoui/agent-harness-shootout/commit/5553d133195412655a3990943310bd9cb85ab3fe))
* **web:** show code, JSON and tables in the shared blocks ([2c5dec7](https://github.com/issamYahiaoui/agent-harness-shootout/commit/2c5dec7446126235d553cb1a6c845fb63430ab36))

## [0.5.0](https://github.com/issamYahiaoui/agent-harness-shootout/compare/v0.4.2...v0.5.0) (2026-12-03)

### Features

* **web:** black and white stylesheet, dark by default with a remembered light switch ([b4bf34f](https://github.com/issamYahiaoui/agent-harness-shootout/commit/b4bf34ff0661e3f64bf71eab1b98c6ecd9782b58))
* **web:** restyle every page without hue: pill controls, hairline borders, states as shapes ([0634ace](https://github.com/issamYahiaoui/agent-harness-shootout/commit/0634ace1592f3b810543d086f42f863faf560a96))

### Bug Fixes

* **demo:** wait for the run the script started, not the auto-started example ([d0606ea](https://github.com/issamYahiaoui/agent-harness-shootout/commit/d0606eaa3f4cacb230bb1db4d5fee7cb66f62ec4))

## [0.4.2](https://github.com/issamYahiaoui/agent-harness-shootout/compare/v0.4.1...v0.4.2) (2026-12-03)

### Bug Fixes

* **deploy:** wait for the new container version before the smoke test ([1b5ef91](https://github.com/issamYahiaoui/agent-harness-shootout/commit/1b5ef91d61607d6a7aaa7ec68aa0c13e40ffcd27))

## [0.4.1](https://github.com/issamYahiaoui/agent-harness-shootout/compare/v0.4.0...v0.4.1) (2026-12-03)

### Bug Fixes

* **deploy:** retry the smoke test's first run while the container is replaced ([566b432](https://github.com/issamYahiaoui/agent-harness-shootout/commit/566b4329feae46241634d913e5135df6b077d103))

## [0.4.0](https://github.com/issamYahiaoui/agent-harness-shootout/compare/v0.3.0...v0.4.0) (2026-12-03)

### Features

* **api:** let a run pin the scripted model and cap request bodies ([29fc54b](https://github.com/issamYahiaoui/agent-harness-shootout/commit/29fc54b67a14cbcc4aed8bdebf11bb6636887050))
* **web:** turn the run page into a playground with presets ([96e4ba3](https://github.com/issamYahiaoui/agent-harness-shootout/commit/96e4ba3e0851e2478f5cb5ec9229005186e431b5))

### Bug Fixes

* **scripts:** stop next-server when the playground test ends ([9d5543d](https://github.com/issamYahiaoui/agent-harness-shootout/commit/9d5543d3ce2f822a0ebfe26d84821000d5f96efe))
* **web:** keep the nav bar inside a phone screen ([d81746d](https://github.com/issamYahiaoui/agent-harness-shootout/commit/d81746d0f553ee476066307ce7334df42a4815a0))

## [0.3.0](https://github.com/issamYahiaoui/agent-harness-shootout/compare/v0.2.0...v0.3.0) (2026-12-02)

### Features

* **api:** report a per-process instance id on /health ([ed5531c](https://github.com/issamYahiaoui/agent-harness-shootout/commit/ed5531cb91e144a923f0b2fb8987d4025d46d25c))
* **deploy:** token-gated container restart route in the API Worker ([249d16f](https://github.com/issamYahiaoui/agent-harness-shootout/commit/249d16fa2a6a720a2ddbb05dd7c9d684f452b8cc))
* **settings:** accept a plain postgres:// or postgresql:// URL such as Neon's ([e1ae657](https://github.com/issamYahiaoui/agent-harness-shootout/commit/e1ae6574f26ad358a277c43083fd962f8e828fde))

## [0.2.0](https://github.com/issamYahiaoui/agent-harness-shootout/compare/v0.1.0...v0.2.0) (2026-12-02)

### Features

* **api:** add FastAPI endpoints for runs, SSE events and the leaderboard ([c584df5](https://github.com/issamYahiaoui/agent-harness-shootout/commit/c584df56220a04b66f8b4265b070b5677f63dc7c))
* **api:** answer 429 with Retry-After past the rate limit or token budget ([69b1a27](https://github.com/issamYahiaoui/agent-harness-shootout/commit/69b1a272a5c2954893cef594d86db7f255ff1262))
* **application:** add ports, run recorder, limit guard and RunTasks use case ([082d466](https://github.com/issamYahiaoui/agent-harness-shootout/commit/082d4665fd89bb2d5a72f58180611d375ac5ae3c))
* **application:** add run events hub and RunService use case ([6005515](https://github.com/issamYahiaoui/agent-harness-shootout/commit/600551599da6669d22e6dda10bd4effe2cb8f290))
* **application:** add TurnSequencer to keep tool calls of a turn in model order ([ce3c449](https://github.com/issamYahiaoui/agent-harness-shootout/commit/ce3c449128d08a45dc88fe846951ecfeba1b004c))
* **cli:** add serve, db upgrade, leaderboard and run --store ([974f824](https://github.com/issamYahiaoui/agent-harness-shootout/commit/974f824edb3ca5947e0345d2c326d5af4d6c187b))
* **cli:** add shootout run and tasks commands with terminal report ([f42ecbe](https://github.com/issamYahiaoui/agent-harness-shootout/commit/f42ecbeb3051f521ed19e59b81dea354c3bcafc9))
* **config:** select a real model with SHOOTOUT_MODEL=openai-compatible ([465eb15](https://github.com/issamYahiaoui/agent-harness-shootout/commit/465eb154c5ccc29d2bdff33344438a05ebc9932e))
* **demo:** generate the README demo GIF and a captioned walkthrough video from Playwright scripts ([9419cca](https://github.com/issamYahiaoui/agent-harness-shootout/commit/9419cca8310df38c63f98860298ce32a1c4eafa0))
* **domain:** add scoring, run records and the leaderboard ([825b305](https://github.com/issamYahiaoui/agent-harness-shootout/commit/825b3059b1c3bf33c63539c78309a67e1d40e998))
* **domain:** add tasks, limits, checkers, messages and C1 trajectory ([6ca6c31](https://github.com/issamYahiaoui/agent-harness-shootout/commit/6ca6c313347fbda04561058e8b7de80c5a690aea))
* **export:** validate C1 trajectories with Pydantic and publish the JSON Schema ([c60ee71](https://github.com/issamYahiaoui/agent-harness-shootout/commit/c60ee7116c8683ea92173b97eac1385e899fb5bc))
* **harness:** add hand-written baseline loop and harness registry ([6557f9b](https://github.com/issamYahiaoui/agent-harness-shootout/commit/6557f9b3d2e17c3255874febc1001d1981d560bb))
* **harness:** add OpenAI Agents SDK and Claude Agent SDK adapters ([2bcb9e0](https://github.com/issamYahiaoui/agent-harness-shootout/commit/2bcb9e0a6b3545c2af24e144c9819ef2220ba957))
* **harness:** add Pydantic AI and LangGraph adapters behind the ChatModel port ([19544a2](https://github.com/issamYahiaoui/agent-harness-shootout/commit/19544a2518d4fb612362922a15e884f374d35759))
* **models:** add an OpenAI-compatible chat completions adapter behind the ChatModel port ([6817a40](https://github.com/issamYahiaoui/agent-harness-shootout/commit/6817a4057708191544aacc4dfb0ffe2684533b0e))
* **models:** add scripted fake model ([12d640a](https://github.com/issamYahiaoui/agent-harness-shootout/commit/12d640a2486ba0dd99d800ef164c7675bdf408ef))
* **models:** serve a local Messages API endpoint backed by the ChatModel port ([514edbd](https://github.com/issamYahiaoui/agent-harness-shootout/commit/514edbd09fdc119562c33ad0f0cef3d10a399228))
* **ops:** add Grafana dashboard and the obs compose profile ([1a43352](https://github.com/issamYahiaoui/agent-harness-shootout/commit/1a433522c52c33864bc2afdc5e8544aee51d0e13))
* **persistence:** store run admissions and monthly token usage in SQL ([101b49f](https://github.com/issamYahiaoui/agent-harness-shootout/commit/101b49f33d29492b3715e55f3a36afbaf921c180))
* **persistence:** store runs as C1 documents with SQLAlchemy and Alembic ([599e89b](https://github.com/issamYahiaoui/agent-harness-shootout/commit/599e89b8b68b55fa494c3fdecc7d19593d525bd5))
* **quota:** add rate limit and monthly token budget rules behind a usage ledger port ([55415da](https://github.com/issamYahiaoui/agent-harness-shootout/commit/55415da9e74606ed2da11e5053abf569795ad3c6))
* **suite:** add ten fixture-backed tasks and fake-model scripts ([4372f4e](https://github.com/issamYahiaoui/agent-harness-shootout/commit/4372f4e7dcebf7dfde020c3711217715836b2646))
* **telemetry:** trace runs, model and tool calls with GenAI semantic conventions v0.1.0 ([bf1cc8f](https://github.com/issamYahiaoui/agent-harness-shootout/commit/bf1cc8fead04e5fc2b2fe62196f30b1ee92cc476))
* **tools:** add FastMCP tool server, fixture HTTP server and MCP toolbox ([28a99e6](https://github.com/issamYahiaoui/agent-harness-shootout/commit/28a99e67c3a6785292153e423be62b46035d993a))
* **web:** add Next.js UI to run, stream, compare and rank harnesses ([d282528](https://github.com/issamYahiaoui/agent-harness-shootout/commit/d282528b1a7d134a5f3659e2b34669ddaefe54de))

### Bug Fixes

* **claude-agent:** ignore leftover files when removing the run's temp config dir ([f7dfba5](https://github.com/issamYahiaoui/agent-harness-shootout/commit/f7dfba57721e942f5c73d0e2b4b48d2191cc0787))
* **harness:** keep the Pydantic AI first-run banner out of the CLI report ([29b2fee](https://github.com/issamYahiaoui/agent-harness-shootout/commit/29b2fee1f005cb098c03897f0bd81e7b7af3f5f3))
* **web:** commit the run permalink page hidden by a root ignore pattern ([c0bbc78](https://github.com/issamYahiaoui/agent-harness-shootout/commit/c0bbc78d863ef94cbf57ee8deda465351b027662))

Releases are cut by semantic-release on every merge to `main`; entries below are generated from
conventional commits. Versions stay below 1.0.0 until the public API is stable (a breaking
change bumps the minor version).
