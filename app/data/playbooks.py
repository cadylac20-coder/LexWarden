"""
Review playbooks: what a careful lawyer checks for each type of document.

THIS FILE IS MEANT TO BE EDITED BY LAWYERS. Each line is plain English in the form
"Topic: what to look for". Change, add or delete lines to match your firm's positions,
commit to GitHub, and the next analysis will use them. No other code needs to change.
"""

PERSPECTIVES = {
    "auto": "the party who did not draft the document, normally the customer, user or recipient of the terms",
    "customer": "the Customer / User / buyer (the party receiving the service or accepting the terms)",
    "provider": "the Vendor / Service provider (the party supplying the service or who drafted the terms)",
    "recipient": "the Receiving Party (the party who receives the other side's confidential information)",
    "discloser": "the Disclosing Party (the party who shares its confidential information)",
}

PLAYBOOKS = {
    "terms_of_service": {
        "label": "Terms of Service / platform terms",
        "checks": [
            "User content licence: what rights the provider takes over content the user uploads or creates (perpetual, irrevocable, sublicensable, 'any purpose', no compensation). Market practice is a limited licence to host and operate the service that ends when the content is deleted.",
            "Data and telemetry use: right to collect, keep, share or sell usage data and derived data; retention after termination; whether privacy-law duties (GDPR/CCPA-type regimes, where relevant) are addressed.",
            "Unilateral changes: right to change terms, features or prices; notice period; whether the user can reject the change and leave with a refund.",
            "Fees and auto-renewal: renewal mechanics, cancellation notice window, price-change notice, refund policy, consequences of late payment.",
            "Suspension and termination: termination for any reason or no reason, notice, data export or return, refund of prepaid fees, which clauses survive.",
            "Warranty disclaimer and liability cap: 'as is' wording, size of the cap compared with fees paid, whether fraud, gross negligence, data breach and statutory rights are carved out.",
            "User indemnity: how broad it is ('arising out of or related to use'), whether the provider's own fault is excluded, who controls the defence.",
            "Dispute resolution: mandatory arbitration, class-action and jury waiver, distant venue, opt-out window, one-sided carve-out letting only the provider go to court.",
            "Governing law and venue: whether the chosen law and forum are reasonable for the user.",
            "Assignment and notices: provider can assign freely but user cannot; notices given merely by posting on the site.",
            "Acceptable use and restrictions: whether limits on the user are reasonable or overbroad.",
            "Security and availability: any uptime, security or breach-notification commitments (often absent).",
        ],
    },
    "vendor_agreement": {
        "label": "Vendor / Services / Supply agreement",
        "checks": [
            "Scope and acceptance: clarity of deliverables, specifications, acceptance criteria and change control.",
            "Fees and payment: price, escalators, payment days, late interest, expenses, taxes, set-off, minimum commitments.",
            "Service levels: uptime or response targets, service credits, 'sole remedy' wording, right to terminate for repeated failure.",
            "IP ownership: who owns deliverables and customisations; background IP; licence scope; third-party and open-source components.",
            "Warranties: conformity to specification, professional standard, non-infringement, remedy for breach, disclaimers.",
            "Limitation of liability: level of the cap (often 12 months' fees or a multiple), mutuality, carve-outs (confidentiality, IP indemnity, data breach, gross negligence or wilful misconduct, death or personal injury), consequential-loss exclusion.",
            "Indemnities: IP infringement, data breach, third-party claims; mutuality; control of defence and settlement.",
            "Term and termination: renewal, termination for cause with a cure period, termination for convenience, insolvency, transition assistance, refunds, return of data.",
            "Data protection and security: processing terms, security standards, breach-notification time, sub-processors, audit rights, data location.",
            "Confidentiality: scope, duration and exclusions.",
            "Subcontracting and assignment: right to subcontract, change of control, key personnel.",
            "Insurance and compliance: required insurance, anti-bribery, sanctions, licences.",
            "Other commercial terms: force majeure, governing law and dispute resolution, publicity, non-solicitation, exclusivity.",
        ],
    },
    "nda": {
        "label": "Non-disclosure agreement (NDA)",
        "checks": [
            "One-way or mutual: whether obligations bind both sides or only one, and whether that matches who is actually disclosing.",
            "Definition of Confidential Information: overbroad ('all information in any form') or dependent on marking; oral disclosures; information shared before the effective date.",
            "Standard exclusions: public domain, already known, independently developed, received from a third party. Their absence is a significant gap.",
            "Permitted purpose and use restriction: whether the purpose is clearly defined and limited.",
            "Permitted recipients and compelled disclosure: employees, advisers and affiliates on a need-to-know basis; duty to give notice before disclosing under legal compulsion.",
            "Term and survival: length of the disclosure period versus the confidentiality tail; perpetual obligations; treatment of trade secrets.",
            "Return or destruction: deadlines, exceptions for backups and legal archives, certification burden.",
            "Residuals clause: freedom to use information retained in unaided memory.",
            "No licence and no warranty: IP stays with the discloser; no accuracy warranty; no duty to proceed with a deal.",
            "Remedies: injunctive relief, indemnity, liquidated damages, attorneys' fees, any one-sided remedy.",
            "Hidden restrictive covenants: non-solicit, non-compete, standstill or exclusivity buried inside the NDA.",
            "Boilerplate: governing law, venue, assignment, entire agreement, counterparts.",
        ],
    },
    "other": {
        "label": "General contract",
        "checks": [
            "Parties, scope and term: are obligations and duration clear.",
            "Payment and commercial terms: price, payment timing, changes.",
            "IP and data: ownership, licences, use of data.",
            "Liability and indemnity: caps, carve-outs, mutuality.",
            "Termination: grounds, notice, cure period, consequences.",
            "Confidentiality and data protection.",
            "Dispute resolution and governing law.",
            "Assignment, amendment and boilerplate that favour one side.",
        ],
    },
}


def format_playbook(key: str) -> str:
    book = PLAYBOOKS.get(key) or PLAYBOOKS["other"]
    return "\n".join(f"- {line}" for line in book["checks"])
