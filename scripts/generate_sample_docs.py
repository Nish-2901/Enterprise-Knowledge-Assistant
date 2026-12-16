"""Generate the fictional Lumora Technologies document set in four formats
(PDF, DOCX, Markdown, TXT) under data/documents/.

Usage:  python scripts/generate_sample_docs.py
Requires: reportlab, python-docx
"""
from __future__ import annotations

from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "data" / "documents"

# Simple markup: "# " = title, "N. Heading" = section, "- " = bullet, else paragraph.
DOCS: dict[str, str] = {}

DOCS["Leave_Policy.pdf"] = """# Leave Policy
Policy code: HR-POL-003. Version 4.1, effective 1 April 2026. Owner: People Operations.
1. Purpose and Scope
This policy explains the types of leave available to employees of Lumora Technologies and how leave is requested, approved and recorded. It applies to all full-time and part-time employees. Contractors and interns follow the terms in their individual agreements. Part-time employees receive leave on a pro-rata basis according to their contracted hours.
2. Leave Year and Accrual
The leave year runs from 1 January to 31 December. Annual leave accrues monthly at a rate of 2 days per completed month of service. Employees who join mid-year receive a pro-rata entitlement from their joining date. Leave cannot be taken in advance of accrual except with written approval from the HR Business Partner.
3. Annual Leave
Full-time employees are entitled to 24 days of paid annual leave per leave year. Annual leave of more than 3 consecutive working days must be requested in PeopleHub at least 7 calendar days in advance. Requests of 3 days or fewer should be submitted at least 2 working days in advance. Managers should respond to leave requests within 3 working days. Managers may decline or reschedule leave during declared business-critical periods, such as quarter-end close for Finance, but must offer alternative dates.
4. Carry-Forward of Annual Leave
Employees may carry forward a maximum of 10 days of unused annual leave into the next leave year. Carried-forward leave must be used by 31 March of the following year; any carried-forward days not used by that date lapse automatically. Unused annual leave above the 10-day limit lapses on 31 December unless an exception is approved by the Head of People Operations because the employee was asked to defer leave for business reasons. Carry-forward is applied automatically in PeopleHub on 1 January.
5. Leave Encashment
Annual leave cannot be encashed while employed. On resignation or termination, up to 15 days of accrued but unused annual leave is paid out at the employee's basic salary rate. Carried-forward days count towards the 15-day encashment limit.
6. Sick Leave
Employees receive 12 days of paid sick leave per leave year. Sick leave does not carry forward and cannot be encashed. A medical certificate from a registered medical practitioner is required for sick leave of more than 2 consecutive working days. Employees must inform their manager before the start of the working day, or as soon as reasonably possible. Extended illness beyond the sick leave balance may be covered by annual leave or by the Long-Term Illness Support provisions in the Benefits Guide.
7. Casual Leave
Employees receive 6 days of casual leave per leave year for personal matters. Casual leave may not be combined with annual leave to extend a holiday and cannot be taken for more than 2 consecutive days. Unused casual leave lapses at the end of the leave year.
8. Parental Leave
Maternity leave: eligible employees receive 26 weeks of fully paid maternity leave for the first two children, and 12 weeks for a third or subsequent child. Adoptive and commissioning mothers receive 12 weeks. Paternity leave: employees receive 10 working days of paid paternity leave, which must be taken within 6 months of the child's birth or adoption. Paternity leave may be taken in up to two blocks. Employees returning from maternity leave may request a phased return of up to 4 weeks at reduced hours.
9. Bereavement Leave
Employees receive up to 5 working days of paid bereavement leave on the death of an immediate family member (spouse or partner, child, parent, sibling, parent-in-law, or grandparent). Up to 2 days may be granted for other relatives at the manager's discretion.
10. Public Holidays
The company observes 12 public holidays per calendar year. The holiday calendar for each office location is published in PeopleHub every December. Employees required to work on a public holiday receive a compensatory day off, to be taken within 60 days.
11. Loss of Pay
Leave taken without an available balance, or absence without approval, is treated as Loss of Pay (LOP). LOP days are deducted from the monthly salary at the daily basic rate. Three or more consecutive days of unapproved absence may lead to disciplinary action under the Code of Conduct.
12. Questions
For leave balance queries, check PeopleHub first. For other questions contact People Operations at hr@lumora.example.
"""

DOCS["Employee_Handbook.pdf"] = """# Employee Handbook
Lumora Technologies. Edition 2026. This handbook summarises key employment terms. Where a detailed policy exists, the detailed policy prevails.
1. About Lumora
Lumora Technologies builds data analytics software for logistics companies. We have offices in Bengaluru, Pune and London, and around 1,200 employees. Our values are Curiosity, Ownership, Candour and Care.
2. Working Hours
Standard working hours are 40 hours per week, Monday to Friday. Core collaboration hours are 11:00 to 16:00 local time, when employees are expected to be available for meetings. Outside core hours, employees may arrange their schedule with their manager's agreement.
3. Probation
New employees serve a probation period of 6 months. The probation review takes place in month 5. Probation may be extended once by up to 3 months. During probation, the notice period is 15 days for either party.
4. Notice Period
After confirmation, the notice period is 60 days for individual contributors and 90 days for employees at Manager level and above. The company may, at its discretion, allow early release or pay salary in lieu of notice. Annual leave cannot be used to shorten the notice period without the manager's approval.
5. Performance Reviews
Performance is reviewed twice a year, in June and December, using the Growth Conversation framework. Ratings from the December review determine annual salary revisions, which take effect from 1 April.
6. Payroll
Salaries are paid on the last working day of each month. Payslips are available in PeopleHub. Reimbursement claims approved by the 20th of a month are paid with that month's salary. For payroll queries, raise a ticket in PeopleHub under the category Payroll.
7. Leave Overview
Employees receive annual leave, sick leave, casual leave and parental leave as described in the Leave Policy (HR-POL-003). Leave is requested and tracked in PeopleHub.
8. Learning and Development
Each employee has an annual learning budget of INR 40,000 for courses, certifications and conferences relevant to their role. Unused learning budget does not carry forward. Certification exam fees are reimbursed only after the exam is passed.
9. Employee Referral Programme
Employees who refer a candidate who is hired and completes 90 days of employment receive a referral bonus of INR 50,000. Referrals for roles marked as critical earn INR 75,000. HR team members and the hiring manager for the role are not eligible.
10. Grievance Procedure
Employees should first raise concerns with their manager. If unresolved within 10 working days, the concern may be escalated to the HR Business Partner. Concerns about harassment or ethics should be reported as described in the Code of Conduct.
"""

DOCS["Benefits_Guide.pdf"] = """# Benefits Guide
Lumora Technologies employee benefits, plan year 2026.
1. Group Health Insurance
All employees are covered by group health insurance from their date of joining. The sum insured is INR 5,00,000 per family per year, covering the employee, spouse or partner, and up to two children. Employees may add dependent parents or parents-in-law by paying a subsidised premium through payroll. Pre-existing conditions are covered from day one. Maternity expenses are covered up to INR 75,000 per delivery.
2. Top-Up Cover
Employees may buy an optional top-up cover of INR 10,00,000 at a group rate during the annual enrolment window in January, or within 30 days of joining.
3. Life and Accident Insurance
Term life insurance cover is three times annual fixed compensation. Personal accident insurance cover is INR 25,00,000. Both are fully paid by the company.
4. Provident Fund and Gratuity
The company contributes 12% of basic salary to the Employees' Provident Fund, matching the employee contribution. Gratuity is payable on completion of 5 years of continuous service, as per applicable law.
5. Wellness
Employees receive an annual wellness allowance of INR 15,000 that can be used for gym memberships, fitness classes, or sports equipment. Claims are submitted in PeopleHub with receipts. The Employee Assistance Programme (EAP) offers free and confidential counselling, available 24x7 at 1800-555-0142.
6. Long-Term Illness Support
Employees with a serious illness who have exhausted their sick leave may receive up to 60 additional days of paid leave per year, subject to medical documentation and approval by the Head of People Operations.
7. Meal and Commute
Employees working from the office receive free lunch on working days. A commute allowance of INR 3,000 per month is paid to employees with an office-first work arrangement.
8. Enrolment and Queries
Benefits enrolment takes place each January in PeopleHub. Life events such as marriage or the birth of a child must be reported within 30 days to add dependants. For benefits queries contact benefits@lumora.example.
"""

DOCS["IT_Security_Policy.docx"] = """# IT and Information Security Policy
Policy code: IT-SEC-001. Version 3.0. Owner: Information Security Team.
1. Scope
This policy applies to all employees, contractors and third parties who use Lumora devices, networks, systems or data.
2. Passwords and Authentication
Passwords must be at least 14 characters long. Passwords for Lumora accounts must be changed every 90 days and cannot reuse any of the last 5 passwords. Multi-factor authentication (MFA) using the Okta Verify app is mandatory for email, VPN and all business applications. Passwords must never be shared, including with IT staff.
3. Company Devices
Laptops are issued with full-disk encryption enabled and must not be disabled. Devices must lock automatically after 5 minutes of inactivity. Employees must install security updates within 7 days of release. Lost or stolen devices must be reported to the IT Service Desk within 1 hour of discovery.
4. Personal Devices
Personal phones may access email and chat only after enrolment in Intune mobile device management. Personal laptops may not be used to access customer data or source code.
5. Remote Access and VPN
Access to internal systems from outside the office requires the GlobalProtect VPN. Public Wi-Fi may be used only with the VPN connected. VPN access problems should be reported to the IT Service Desk.
6. Software Installation
Only software available in the Company Portal may be installed. Requests for other software are raised as an IT ticket and require approval from the Information Security Team. Use of unapproved generative AI tools with company or customer data is prohibited; approved tools are listed on the intranet.
7. Data Classification
Data is classified as Public, Internal, Confidential or Restricted. Confidential and Restricted data must not be stored on USB drives or personal cloud storage. Customer data is Restricted by default.
8. Email and Phishing
Suspicious emails must be reported using the Report Phish button in Outlook. Do not click links or open attachments from unknown senders. Employees complete mandatory security awareness training every 6 months.
9. Incident Reporting
Suspected security incidents must be reported immediately to security@lumora.example or by calling the IT Service Desk on extension 4357. Do not try to investigate the incident yourself.
10. Violations
Violations of this policy may result in disciplinary action up to and including termination, and loss of system access.
"""

DOCS["Travel_and_Expense_Policy.docx"] = """# Travel and Expense Policy
Policy code: FIN-POL-007. Version 2.3. Owner: Finance.
1. Approval
All business travel must be approved in advance by the employee's manager through the Travel Desk portal. International travel additionally requires approval from the department head. Bookings should be made at least 14 days in advance for international travel and 7 days in advance for domestic travel where possible.
2. Air Travel
Domestic flights are booked in economy class. International flights of more than 8 hours may be booked in premium economy. Business class requires approval from the CFO. All flights must be booked through the Travel Desk.
3. Hotel Accommodation
Hotel limits per night: Tier-1 cities (Mumbai, Delhi, Bengaluru, Hyderabad, Chennai, Pune) INR 8,000; other domestic cities INR 5,000; international travel USD 200, or GBP 180 in London. Stays above the limit require manager approval with justification.
4. Per Diem
A daily allowance covers meals and incidental expenses: INR 2,000 per day for domestic travel and USD 75 per day for international travel. Per diem is not paid for days when meals are provided by a client or conference. Travel of less than 8 hours in a day receives half the per diem.
5. Ground Transport
Employees may use app-based taxis or public transport. Self-driven personal vehicles are reimbursed at INR 12 per kilometre. Car rentals require prior approval.
6. Expense Claims
Expense claims must be submitted in PeopleHub within 30 days of the end of the trip, with itemised receipts for any expense above INR 500. Claims submitted after 60 days will not be reimbursed. Claims approved by the 20th of a month are paid with that month's salary.
7. Non-Reimbursable Expenses
Alcohol, personal entertainment, minibar charges, fines and traffic penalties, and upgrades not approved in advance are not reimbursed.
8. Corporate Card
Employees who travel more than four times a year may apply for a corporate card. Personal use of the corporate card is not permitted.
"""

DOCS["Remote_Work_Policy.docx"] = """# Hybrid and Remote Work Policy
Policy code: HR-POL-011. Version 1.4. Owner: People Operations.
1. Work Arrangements
Lumora uses a hybrid model. Employees are expected in the office 3 days per week, with Tuesday and Thursday as team anchor days. Employees may work from home up to 2 days per week. Fully remote arrangements are approved only by the department head for specific roles.
2. Eligibility
Employees become eligible for hybrid working after completing probation. During probation, employees work from the office 4 days per week to support onboarding.
3. Working From Another Location
Employees may work from a location other than their home or office for up to 15 working days per calendar year, within the same country, with manager approval. Working from abroad is not permitted without approval from People Operations and Legal, due to tax and immigration rules.
4. Home Office Setup
Employees receive a one-time home office allowance of INR 20,000 for a chair, desk or monitor, claimable within the first 6 months after becoming eligible. An internet allowance of INR 1,500 per month is paid to employees on a hybrid arrangement.
5. Expectations
Employees working remotely must be reachable during core collaboration hours, keep their camera on for team meetings where practical, and follow the IT and Information Security Policy, including use of the VPN.
6. Changes to Arrangements
Managers may require additional office days for business needs with at least one week's notice.
"""

DOCS["Code_of_Conduct.md"] = """# Code of Business Conduct
Policy code: LEG-POL-001. Owner: Legal and Compliance.
1. Our Commitment
Every employee is expected to act with integrity, treat colleagues with respect, and comply with the law and company policies.
2. Respectful Workplace
Lumora has zero tolerance for harassment, bullying or discrimination based on gender, religion, caste, ethnicity, age, disability, sexual orientation or any other protected characteristic. Complaints of sexual harassment are handled by the Internal Committee (IC) in line with the POSH Act. Complaints can be made to ic@lumora.example.
3. Conflicts of Interest
Employees must disclose any situation where personal interests may conflict with the company's interests, such as a financial interest in a supplier or a close relative working for a competitor. Disclosures are made through the Compliance portal within 30 days of becoming aware of the conflict. Outside employment or paid consulting requires prior written approval from the manager and HR.
4. Gifts and Hospitality
Employees may accept gifts from vendors, customers or partners with a value of up to INR 3,000 per occasion. Gifts above this value must be declined or reported to Compliance within 7 days. Cash, gift cards and vouchers must never be accepted, regardless of value. Gifts must never be offered or accepted during an active procurement or contract negotiation.
5. Anti-Bribery
Offering, paying or accepting bribes or facilitation payments of any kind is prohibited.
6. Confidentiality
Employees must protect confidential information about Lumora, its customers and partners, during and after employment.
7. Social Media
Employees must not share confidential information on social media or speak on behalf of Lumora without approval from the Communications team.
8. Speaking Up
Concerns about ethics violations can be reported to an employee's manager, to HR, or anonymously through the Ethics Hotline at ethics.lumora.example. Lumora prohibits retaliation against anyone who raises a concern in good faith.
9. Consequences
Breaches of this Code may lead to disciplinary action up to and including termination of employment.
"""

DOCS["Company_FAQ.txt"] = """# Company FAQ
Frequently asked questions from Lumora employees. Updated November 2026.
1. How do I check my leave balance
Log in to PeopleHub and open My Leave. Balances update on the 1st of every month.
2. Who do I contact for payroll questions
Raise a ticket in PeopleHub under the category Payroll. Typical response time is 2 working days.
3. How do I reset my password or fix VPN access
Use the self-service reset at password.lumora.example. If the GlobalProtect VPN still fails, contact the IT Service Desk at extension 4357 or itsupport@lumora.example. The Service Desk is available 8:00 to 22:00 on weekdays.
4. When is the office open
Offices are open from 7:00 to 22:00 on weekdays. Weekend access requires prior approval from Facilities.
5. How do I book a meeting room
Book meeting rooms through Outlook room finder. Rooms not checked in within 10 minutes are released automatically.
6. Where can I find the holiday calendar
The public holiday calendar for each office is published in PeopleHub every December.
7. How do I update my bank details
Update bank details in PeopleHub under My Profile. Changes made after the 15th take effect the following month.
8. Can I bring a guest to the office
Yes. Register visitors in the Visitor app at least one day in advance. Visitors must be accompanied at all times.
9. How do I get a new laptop or accessory
Raise a request in the IT Company Portal. Laptops are refreshed every 4 years.
10. What is the dress code
Business casual. Client-facing meetings may require formal attire.
"""


def _parse(text: str):
    for line in text.strip().splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("# "):
            yield "title", line[2:]
        elif line[:1].isdigit() and ". " in line[:5] and len(line) < 75 and not line.endswith("."):
            yield "heading", line
        elif line.startswith("- "):
            yield "bullet", line[2:]
        else:
            yield "para", line


def write_pdf(path: Path, text: str) -> None:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    styles = getSampleStyleSheet()
    story = []
    for kind, content in _parse(text):
        if kind == "title":
            story += [Paragraph(content, styles["Title"]), Spacer(1, 0.3 * cm)]
        elif kind == "heading":
            story.append(Paragraph(content, styles["Heading2"]))
        elif kind == "bullet":
            story.append(Paragraph(content, styles["Normal"], bulletText="•"))
        else:
            story += [Paragraph(content, styles["BodyText"]), Spacer(1, 0.15 * cm)]
    SimpleDocTemplate(str(path), pagesize=A4, title=path.stem.replace("_", " "),
                      leftMargin=2.2 * cm, rightMargin=2.2 * cm).build(story)


def write_docx(path: Path, text: str) -> None:
    from docx import Document

    doc = Document()
    for kind, content in _parse(text):
        if kind == "title":
            doc.add_heading(content, level=0)
        elif kind == "heading":
            doc.add_heading(content, level=1)
        elif kind == "bullet":
            doc.add_paragraph(content, style="List Bullet")
        else:
            doc.add_paragraph(content)
    doc.save(str(path))


def write_markdown(path: Path, text: str) -> None:
    lines = []
    for kind, content in _parse(text):
        lines.append({"title": f"# {content}\n", "heading": f"\n## {content}\n",
                      "bullet": f"- {content}"}.get(kind, f"{content}\n"))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_text(path: Path, text: str) -> None:
    lines = []
    for kind, content in _parse(text):
        if kind == "title":
            lines += [content.upper(), "=" * len(content), ""]
        elif kind == "heading":
            lines += ["", content]
        else:
            lines.append(content)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


WRITERS = {".pdf": write_pdf, ".docx": write_docx, ".md": write_markdown, ".txt": write_text}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, text in DOCS.items():
        path = OUT / name
        WRITERS[path.suffix](path, text)
        print(f"wrote {path.relative_to(OUT.parents[1])}")


if __name__ == "__main__":
    main()
