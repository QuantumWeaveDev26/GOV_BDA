# BDA to e-Office preview

| BDA register | Proposed NIC field | Value in preview |
| --- | --- | --- |
| NIC-assigned file number | `FileNo` | Null until assigned by NIC |
| Case reference | `Subject` | Court compliance and case reference |
| Legal Cell approved direction | `OperativeDirection` | Exact approved text |
| Verified deadline | `DueDate` | ISO date or null |
| Assigned officer | `WingOfficer` | BDA account identifier or null |
| Active related cases | `caseLinks` | BDA metadata outside the NIC payload |

The preview and download use the same JSON and include the BDA direction ID for reconciliation. The approved NIC specification and agency identifiers will be confirmed during the pilot.

BDA Legal Cell approval → JSON preview → authorised gateway → NIC e-Office

NIC receipt → authorised gateway → BDA registers the NIC file number
