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
    "employee": "the Employee (the individual being hired)",
    "employer": "the Employer (the company hiring the individual)",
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
    "employment_agreement": {
        "label": "Employment agreement / appointment letter",
        "checks": [
            "Notice period and termination: length of notice for each side, whether the company can pay in lieu while the employee cannot, shortfall recovery, and whether the notice can be extended or run alongside leave.",
            "Termination without notice: how 'cause' is defined and whether it rests on the company's own opinion; vague grounds such as 'any act adverse to the company's interests'; whether salary or benefits are forfeited.",
            "Probation: length, whether the company can extend it at will, and what protection applies during it.",
            "Post-employment restrictions: non-compete and non-solicit scope, duration and territory. Enforceability varies a great deal between countries (some, including India, restrict post-employment non-competes), so flag this for a lawyer to confirm.",
            "Liquidated damages and recovery of money: fixed penalties, repayment of salary or benefits on resignation or on a failed background check, bonus or training clawbacks, and deductions from pay or set-off against dues.",
            "Pay and benefits: right to change salary components, discretionary benefits, withheld pay when notice is not served, confidentiality of pay, and whether increments are guaranteed or purely discretionary.",
            "Place of work, transfers and remote work: transfer rights, who bears remote-working costs, and the duty to be available.",
            "Working hours: overtime, weekend or holiday work, travel outside hours, and duties outside the job description.",
            "Exclusivity and moonlighting: a ban on any other work, paid or unpaid, and whether permission can be refused without reason.",
            "Confidentiality and inventions: scope and duration of confidentiality, ownership of what the employee creates (including outside work hours), and whether the separate agreement referred to is shown up front.",
            "Employee indemnity and liability: broad indemnities, liability 'in the opinion of the company', and no matching duty on the company.",
            "Background checks and conditions: verification by the company or its clients, termination and refund of pay if results differ, medical examinations, and indemnity for missing relieving letters.",
            "Personal data and consent: breadth of consent, sharing with clients and third parties, use of photos or credentials in marketing even after leaving, and the ability to withdraw consent.",
            "Dispute resolution: arbitration terms, who appoints the arbitrator, venue, and any clause making the employer's CEO or nominee the final decision-maker.",
            "Policies and changes: terms that may be changed by the company alone, incorporation of handbooks or policies not provided, and whether the employee has had a copy.",
            "Exit documents: conditions for issuing relieving, service or experience letters, final settlement timing, and return of company property.",
            "Non-disparagement and conduct: how broad the restriction is, its duration, and whether it carves out truthful statements to authorities, in legal proceedings and protected disclosures.",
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
