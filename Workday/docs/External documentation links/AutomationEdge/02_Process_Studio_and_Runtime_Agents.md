# Process Studio & Runtime Agents

- **Namespace**: `SRC-AE-*` (External AutomationEdge Reference Library)
- **Purpose**: Local `8.5.0`/`8.4.0` Process Studio and Runtime Agent (`Build 12`) installations, plugin sync skew, and workflow assignment.
- **Master Catalog**: [`AUTOMATIONEDGE_SOURCE_CATALOG.json`](./AUTOMATIONEDGE_SOURCE_CATALOG.json) | [`README.md`](./README.md)

---

### SRC-AE-001 — Local AutomationEdge Process Studio Installations Inventory (PS 8.5.0 / 8.4.0)
- **Source ID**: `SRC-AE-001`
- **Title**: Local AutomationEdge Process Studio Installations Inventory (PS 8.5.0 / 8.4.0)
- **Publisher**: Local Environment Inspection (AutomationEdge Process Studio)
- **Exact URL**: local://D:/Applications/Process-Studio-EDGEAI (redacted host/org configs)
- **Product / Service Area**: AutomationEdge Process Studio
- **Version**: 8.5.0 (3 instances, JRE 21.0.11); 8.4.0 (1 instance, JRE 21.0.9)
- **Access Status**: Environment Observed (Local Windows 11, Read-Only; remote AE Server credentials redacted)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_ENVIRONMENT_OBSERVED`
- **Verified Content / Sections**: process-studio/lib/process-studio-*-8.5.0.jar; psplugins/ inventories across 4 PS installs; zero workday plugin folders found
- **Related Workday OQs & KB**: `WD-OQ-001`, `WD-OQ-011` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: PS-EDGEAI has 105 plugins (incl. Web-Services 4.4-R4.7, XML 6.1-R4.7, Human-in-Loop 1.3-R4.7, Advanced-REST-Client 6.5-R4.7); PS-NARAYAN_JAGTAP has 101 plugins (ARC 6.6-R4.8, XML 6.1-R4.7, NO Web-Services or Human-in-Loop); t4_Process-Studio-US_MSP has 7 plugins; Z_Process-Studio-NARAYAN_JAGTAP1 is 8.4.0 with 0 psplugins.

### SRC-AE-002 — Local AutomationEdge Runtime Agent Installations & Synced Plugin Inventory
- **Source ID**: `SRC-AE-002`
- **Title**: Local AutomationEdge Runtime Agent Installations & Synced Plugin Inventory
- **Publisher**: Local Environment Inspection (AutomationEdge Agent 8.5.0 Build 12)
- **Exact URL**: local://D:/Applications/Agent/ae-agent (and D:/Applications/T4ae-agent-US_MSP/ae-agent)
- **Product / Service Area**: AutomationEdge Runtime Agent
- **Version**: ae.version = 8.5.0, ae.build.number = 12 (JRE 21.0.11)
- **Access Status**: Environment Observed (Agents registered=true, currently stopped; ports 8121 and 8100)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_ENVIRONMENT_OBSERVED`
- **Verified Content / Sections**: conf/aeagent.properties (non-secret keys) and psplugins/ directories
- **Related Workday OQs & KB**: `WD-OQ-001`, `WD-OQ-011` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: CRITICAL SKEW: Default Agent only has 4 synced plugins (292_Advanced-REST-Client 6.5-R4.7, 297_AE-Core 3.2-R4.7, 340_OOTB-Plugin 13.3-R4.7, 357_Utility 7.6-R4.7). T4 Agent has 6 synced plugins (ARC, AE-Core, OOTB, Jira, Utility, ServiceNow). Neither Agent has Web-Services, XML, Human-in-Loop, Python-Script, or Powershell-Script synced.

### SRC-AE-009 — AE User Guide 8.5 — Process Studio Overview
- **Source ID**: `SRC-AE-009`
- **Title**: AE User Guide 8.5 — Process Studio Overview
- **Publisher**: AutomationEdge Technologies, Inc.
- **Exact URL**: https://docs.automationedge.com/platform/aeug/8.5/ps/
- **Product / Service Area**: Process Studio User Guide
- **Version**: 8.5
- **Access Status**: Public (HTTP 200)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Verified Content / Sections**: Downloading Process Studio, connecting to AE Server, syncing plugins
- **Related Workday OQs & KB**: `WD-OQ-011` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: Documents PS-to-Server plugin synchronization lifecycle.

### SRC-AE-012 — AE User Guide 8.5 — Agents Overview
- **Source ID**: `SRC-AE-012`
- **Title**: AE User Guide 8.5 — Agents Overview
- **Publisher**: AutomationEdge Technologies, Inc.
- **Exact URL**: https://docs.automationedge.com/platform/aeug/8.5/agents/
- **Product / Service Area**: Runtime Agents Architecture
- **Version**: 8.5
- **Access Status**: Public (HTTP 200)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Verified Content / Sections**: Standard Agents (unattended), Assisted Agents, Controller Agents (ae.feature.use-agent-controller.enabled)
- **Related Workday OQs & KB**: `WD-OQ-011` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: Confirms local Agents run unattended workflows; assigning a workflow to multiple Agents uses random load distribution.

### SRC-AE-013 — AE User Guide 8.5 — Work with Agent List: Agents
- **Source ID**: `SRC-AE-013`
- **Title**: AE User Guide 8.5 — Work with Agent List: Agents
- **Publisher**: AutomationEdge Technologies, Inc.
- **Exact URL**: https://docs.automationedge.com/platform/aeug/8.5/agents/agentlist
- **Product / Service Area**: Agent Monitoring & Execution Threads
- **Version**: 8.5
- **Access Status**: Public (HTTP 200)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Verified Content / Sections**: Registered agent monitoring, concurrent threads, plugin synchronization on Agent start
- **Related Workday OQs & KB**: `WD-OQ-011`, `WD-OQ-015` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: Explains why only enabled/assigned plugins sync down to the Agent.

### SRC-AE-014 — AE User Guide 8.5 — Work with Workflow Assignment
- **Source ID**: `SRC-AE-014`
- **Title**: AE User Guide 8.5 — Work with Workflow Assignment
- **Publisher**: AutomationEdge Technologies, Inc.
- **Exact URL**: https://docs.automationedge.com/platform/aeug/8.5/agents/workflowassignment
- **Product / Service Area**: Agent-to-Workflow Routing
- **Version**: 8.5
- **Access Status**: Public (HTTP 200)
- **Date Accessed**: 2026-12-14
- **Verification Status**: `OFFICIAL_PUBLIC_VERIFIED`
- **Verified Content / Sections**: Explicit assignment requirement (max 500 workflows per Agent)
- **Related Workday OQs & KB**: `WD-OQ-011` | `kb/09_automationedge_and_entra_boundaries.md`
- **Notes**: No workflow can run on an Agent without explicit Workflow Assignment on AE Server.
