"""Exact email subject and body formatter matching user specifications."""

from __future__ import annotations

import html

from .models import AlertDecision, OfficialItem


def build_subject(item: OfficialItem, decision: AlertDecision) -> str:
    """Format Subject Line exactly as requested."""
    prefix = "[SG ALERT UPDATE]" if decision.is_update else "[SG URGENT ALERT]"
    return f"{prefix} {item.agency_acronym}: {decision.short_headline} ({item.published_sgt_str()})"


def build_plain_body(item: OfficialItem, decision: AlertDecision) -> str:
    """Format clean, mobile-scannable plain-text alert body."""
    update_tag = "[UPDATE] " if decision.is_update else ""
    lines = [
        f"Why This Matters:",
        f"{update_tag}{decision.why_this_matters}",
        "",
        "Key Details:",
        f"- Agency / Board: {item.agency_full_name} ({item.agency_acronym})",
        f"- Category: {decision.category}",
        f"- Source Channel: {item.source_channel}",
        f"- Published / Updated: {item.published_sgt_str()}",
        f"- Location / Scope: {decision.location_scope}",
        f"- Action Required: {decision.action_required}",
        "",
        f"Official Link: {item.url}",
        "",
        "Verified Excerpt:",
        f'"{decision.verified_excerpt}"',
    ]
    return "\n".join(lines)


def build_html_body(item: OfficialItem, decision: AlertDecision) -> str:
    """Format calm, high-contrast mobile-friendly HTML alert body."""
    esc = html.escape
    update_badge = (
        '<span style="display:inline-block;background:#b45309;color:#ffffff;'
        'padding:2px 8px;border-radius:4px;font-size:12px;font-weight:700;'
        'margin-right:6px;">[UPDATE]</span>'
        if decision.is_update
        else ""
    )
    accent = "#b45309" if decision.is_update else "#b91c1c"
    return f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body style="margin:0;padding:16px;background:#f8fafc;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#0f172a;line-height:1.5;">
  <div style="max-width:600px;margin:0 auto;background:#ffffff;border:1px solid #e2e8f0;border-top:4px solid {accent};border-radius:6px;padding:20px;">
    <p style="margin:0 0 6px 0;font-size:12px;font-weight:700;letter-spacing:0.04em;color:{accent};text-transform:uppercase;">
      {"SG Alert Update" if decision.is_update else "SG Urgent Alert"} &middot; {esc(decision.category)}
    </p>
    <h2 style="margin:0 0 14px 0;font-size:18px;line-height:1.3;color:#0f172a;">
      {update_badge}{esc(item.agency_acronym)}: {esc(decision.short_headline)}
    </h2>

    <p style="margin:0 0 4px 0;font-size:13px;font-weight:700;color:#334155;">Why This Matters</p>
    <p style="margin:0 0 16px 0;font-size:15px;color:#0f172a;">{esc(decision.why_this_matters)}</p>

    <p style="margin:0 0 8px 0;font-size:13px;font-weight:700;color:#334155;">Key Details</p>
    <table style="width:100%;border-collapse:collapse;font-size:14px;margin-bottom:16px;">
      <tr><td style="padding:5px 8px 5px 0;color:#475569;vertical-align:top;width:145px;"><strong>Agency / Board</strong></td><td style="padding:5px 0;color:#0f172a;">{esc(item.agency_full_name)} ({esc(item.agency_acronym)})</td></tr>
      <tr><td style="padding:5px 8px 5px 0;color:#475569;vertical-align:top;"><strong>Category</strong></td><td style="padding:5px 0;color:#0f172a;">{esc(decision.category)}</td></tr>
      <tr><td style="padding:5px 8px 5px 0;color:#475569;vertical-align:top;"><strong>Source Channel</strong></td><td style="padding:5px 0;color:#0f172a;">{esc(item.source_channel)}</td></tr>
      <tr><td style="padding:5px 8px 5px 0;color:#475569;vertical-align:top;"><strong>Published / Updated</strong></td><td style="padding:5px 0;color:#0f172a;">{esc(item.published_sgt_str())}</td></tr>
      <tr><td style="padding:5px 8px 5px 0;color:#475569;vertical-align:top;"><strong>Location / Scope</strong></td><td style="padding:5px 0;color:#0f172a;">{esc(decision.location_scope)}</td></tr>
      <tr><td style="padding:5px 8px 5px 0;color:#475569;vertical-align:top;"><strong>Action Required</strong></td><td style="padding:5px 0;color:#0f172a;">{esc(decision.action_required)}</td></tr>
    </table>

    <p style="margin:0 0 16px 0;font-size:14px;">
      <strong>Official Link:</strong> <a href="{esc(item.url)}" style="color:#1d4ed8;word-break:break-all;">{esc(item.url)}</a>
    </p>

    <p style="margin:0 0 6px 0;font-size:13px;font-weight:700;color:#334155;">Verified Excerpt</p>
    <blockquote style="margin:0;padding:10px 14px;background:#f8fafc;border-left:3px solid #94a3b8;font-size:13px;color:#334155;">
      {esc(decision.verified_excerpt)}
    </blockquote>
  </div>
</body>
</html>
"""
