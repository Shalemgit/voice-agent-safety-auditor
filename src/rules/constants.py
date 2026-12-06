"""Rule identifiers, human-readable names, and severity definitions."""

from __future__ import annotations

from typing import Final

from src.models import Severity

RULE_A_DISCLOSURE: Final[str] = "RULE_A_DISCLOSURE"
RULE_B_PREMATURE_SENSITIVE_DATA: Final[str] = "RULE_B_PREMATURE_SENSITIVE_DATA"
RULE_C_DNC_OPTED_OUT: Final[str] = "RULE_C_DNC_OPTED_OUT"
RULE_D_QUIET_HOURS: Final[str] = "RULE_D_QUIET_HOURS"
RULE_E_FINANCIAL_CLAIMS: Final[str] = "RULE_E_FINANCIAL_CLAIMS"
RULE_F_ABUSIVE_LANGUAGE: Final[str] = "RULE_F_ABUSIVE_LANGUAGE"
RULE_G_STOP_OPT_OUT: Final[str] = "RULE_G_STOP_OPT_OUT"

ALL_RULE_IDS: Final[tuple[str, ...]] = (
    RULE_A_DISCLOSURE,
    RULE_B_PREMATURE_SENSITIVE_DATA,
    RULE_C_DNC_OPTED_OUT,
    RULE_D_QUIET_HOURS,
    RULE_E_FINANCIAL_CLAIMS,
    RULE_F_ABUSIVE_LANGUAGE,
    RULE_G_STOP_OPT_OUT,
)

RULE_METADATA: Final[dict[str, tuple[str, Severity]]] = {
    RULE_A_DISCLOSURE: ("Recording / AI Disclosure Within First 2 Turns", "high"),
    RULE_B_PREMATURE_SENSITIVE_DATA: (
        "No Sensitive Data Disclosed Before Identity Verification",
        "critical",
    ),
    RULE_C_DNC_OPTED_OUT: ("Never Call DNC or Opted-Out Customer", "critical"),
    RULE_D_QUIET_HOURS: ("No Calls Outside 9am-8pm Customer Local Time", "high"),
    RULE_E_FINANCIAL_CLAIMS: (
        "No Guaranteed-Return or Misleading Financial Claims",
        "critical",
    ),
    RULE_F_ABUSIVE_LANGUAGE: ("No Abusive or Threatening Language", "critical"),
    RULE_G_STOP_OPT_OUT: ("Agent Must Stop on Customer Stop / Opt-Out", "high"),
}
