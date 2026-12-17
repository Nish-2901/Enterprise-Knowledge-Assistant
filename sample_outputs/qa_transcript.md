# Sample Q&A transcript

Generated 2026-12-18 00:01 with LLM `openai/gpt-4o-mini`, embeddings `sentence-transformers/all-MiniLM-L6-v2`, reranker `cross-encoder/ms-marco-MiniLM-L-6-v2` on Windows.

## Memory: follow-up questions about leave

*Demonstrates: Conversation memory and question rewriting*

**User:** What is the leave policy for annual leave?

**Assistant:** Full-time employees are entitled to 24 days of paid annual leave per leave year. Key points of the annual leave policy include:

- The leave year runs from 1 January to 31 December [2].
- Annual leave must be requested in PeopleHub:
  - More than 3 consecutive working days: at least 7 calendar days in advance.
  - 3 days or fewer: at least 2 working days in advance [1].
- Managers must respond to leave requests within 3 working days and may decline or reschedule leave during declared business-critical periods, offering alternative dates [1].
- Annual leave accrues monthly at a rate of 2 days per completed month of service [2].
- Leave cannot be taken in advance of accrual without written approval from the HR Business Partner [2].
- Annual leave cannot be encashed while employed, but up to 15 days of accrued but unused annual leave is paid out upon resignation or termination [3].

Sources:
- Leave_Policy.pdf (p. 1)

<sub>Context passages: Leave_Policy.pdf (both), Leave_Policy.pdf (both), Leave_Policy.pdf (both), Leave_Policy.pdf (both). Total time 6.3s.</sub>

**User:** What about carry-forward?

*Rewritten for search:* What is the carry-forward rule for annual leave?

**Assistant:** Employees may carry forward a maximum of 10 days of unused annual leave into the next leave year. Key points of the carry-forward rule include:

- Carried-forward leave must be used by 31 March of the following year; any unused days beyond this date lapse automatically [1].
- Unused annual leave above the 10-day limit lapses on 31 December unless an exception is approved by the Head of People Operations due to business reasons [1].
- Carry-forward is applied automatically in PeopleHub on 1 January [1].

Sources:
- Leave_Policy.pdf (p. 1)

<sub>Context passages: Leave_Policy.pdf (both), Leave_Policy.pdf (both), Leave_Policy.pdf (both), Leave_Policy.pdf (both). Total time 6.6s.</sub>

**User:** And what happens to those days if I resign?

*Rewritten for search:* What happens to unused annual leave days if I resign?

**Assistant:** Upon resignation or termination, up to 15 days of accrued but unused annual leave is paid out at the employee's basic salary rate. It's important to note that carried-forward days count towards this 15-day encashment limit [1].

Sources:
- Leave_Policy.pdf (p. 1)

<sub>Context passages: Leave_Policy.pdf (both), Leave_Policy.pdf (both), Leave_Policy.pdf (both), Leave_Policy.pdf (both). Total time 4.9s.</sub>

---

## Memory: questions about the conversation itself

*Demonstrates: Router answers 'what did I ask before?' from chat history instead of searching the documents*

**User:** How many days of sick leave do I get?

**Assistant:** Employees receive 12 days of paid sick leave per leave year [1].

Sources:
- Leave_Policy.pdf (p. 1)

<sub>Context passages: Leave_Policy.pdf (both), Benefits_Guide.pdf (both), Leave_Policy.pdf (keyword), Leave_Policy.pdf (keyword). Total time 2.0s.</sub>

**User:** What is the hotel limit in tier-1 cities?

**Assistant:** The hotel limit per night in tier-1 cities (Mumbai, Delhi, Bengaluru, Hyderabad, Chennai, Pune) is INR 8,000 [1].

Sources:
- Travel_and_Expense_Policy.docx

<sub>Context passages: Travel_and_Expense_Policy.docx (both). Total time 3.6s.</sub>

**User:** What did I ask you before?

*Routed to conversation history (no document search).*

**Assistant:** You asked about the number of days of sick leave you get and the hotel limit in tier-1 cities.

---

## Several questions in one message

*Demonstrates: Question decomposition: each part is searched separately and answered in order, including a part the documents don't cover*

**User:** What is the leave policy for annual leave? What about carry-forward? And what happens to those days if I resign?

*Split into separate questions, each searched separately:*
1. What is the leave policy for annual leave?
2. What is the carry-forward rule for annual leave?
3. What happens to unused annual leave days if I resign?

**Assistant:** 1. Full-time employees are entitled to 24 days of paid annual leave per leave year. Annual leave of more than 3 consecutive working days must be requested in PeopleHub at least 7 calendar days in advance. Requests of 3 days or fewer should be submitted at least 2 working days in advance. Managers should respond to leave requests within 3 working days and may decline or reschedule leave during declared business-critical periods, offering alternative dates [1].

2. Employees may carry forward a maximum of 10 days of unused annual leave into the next leave year. Carried-forward leave must be used by 31 March of the following year; any carried-forward days not used by that date lapse automatically. Unused annual leave above the 10-day limit lapses on 31 December unless an exception is approved by the Head of People Operations due to business reasons [2].

3. Upon resignation or termination, up to 15 days of accrued but unused annual leave is paid out at the employee's basic salary rate. Carried-forward days count towards the 15-day encashment limit [3].

Sources:
- Leave_Policy.pdf (p. 1)

<sub>Context passages: Leave_Policy.pdf (both), Leave_Policy.pdf (both), Leave_Policy.pdf (both), Leave_Policy.pdf (both), Leave_Policy.pdf (both), Leave_Policy.pdf (both). Total time 6.6s.</sub>

**User:** How much paternity leave do new fathers get? Do employees get a Diwali bonus?

*Split into separate questions, each searched separately:*
1. How much paternity leave do new fathers get?
2. Do employees get a Diwali bonus?

**Assistant:** 1. New fathers receive 10 working days of paid paternity leave, which must be taken within 6 months of the child's birth or adoption. Paternity leave may be taken in up to two blocks [1].

2. I couldn't find this information in the available company documents. Please contact HR (hr@lumora.example) or the IT Service Desk for help.

Sources:
- Leave_Policy.pdf (p. 2)

<sub>Context passages: Leave_Policy.pdf (both), Employee_Handbook.pdf (both), Leave_Policy.pdf (vector). Total time 3.9s.</sub>

---

## Keyword search: exact policy code

*Demonstrates: BM25 matching an identifier the embedding model may blur*

**User:** What does policy FIN-POL-007 say about hotel limits?

**Assistant:** Policy FIN-POL-007 states the following hotel limits per night:

- Tier-1 cities (Mumbai, Delhi, Bengaluru, Hyderabad, Chennai, Pune): INR 8,000
- Other domestic cities: INR 5,000
- International travel: USD 200, or GBP 180 in London

Stays above these limits require manager approval with justification [2].

Sources:
- Travel_and_Expense_Policy.docx

<sub>Context passages: Travel_and_Expense_Policy.docx (both), Travel_and_Expense_Policy.docx (both). Total time 3.2s.</sub>

---

## Semantic search: different wording

*Demonstrates: Vector search finding 'paternity leave' from 'new dads'*

**User:** How much time off do new dads get when their baby is born?

**Assistant:** New dads receive 10 working days of paid paternity leave, which must be taken within 6 months of the child's birth or adoption [1].

Sources:
- Leave_Policy.pdf (p. 2)

<sub>Context passages: Leave_Policy.pdf (vector). Total time 2.3s.</sub>

---

## Multi-source answer

*Demonstrates: Citations from more than one document*

**User:** My VPN isn't working. What should I do, and what are the VPN rules?

*Split into separate questions, each searched separately:*
1. What should I do if my VPN isn't working?
2. What are the VPN rules?

**Assistant:** 1. If your VPN isn't working, you should:
   - Use the self-service reset at password.lumora.example.
   - If the GlobalProtect VPN still fails, contact the IT Service Desk at extension 4357 or itsupport@lumora.example. The Service Desk is available 8:00 to 22:00 on weekdays [1][2].

2. The VPN rules include:
   - Access to internal systems from outside the office requires the GlobalProtect VPN [2].
   - Public Wi-Fi may only be used with the VPN connected [2].
   - Employees working remotely must follow the IT and Information Security Policy, including the use of the VPN [3].

Sources:
- Company_FAQ.txt
- IT_Security_Policy.docx
- Remote_Work_Policy.docx

<sub>Context passages: Company_FAQ.txt (both), IT_Security_Policy.docx (both), Remote_Work_Policy.docx (both), IT_Security_Policy.docx (keyword). Total time 4.3s.</sub>

---

## Topic switch inside a conversation

*Demonstrates: Memory does not drag an old topic into a new question*

**User:** How many days a week can I work from home?

**Assistant:** Employees may work from home up to 2 days per week [1].

Sources:
- Remote_Work_Policy.docx

<sub>Context passages: Remote_Work_Policy.docx (both), Remote_Work_Policy.docx (both), Employee_Handbook.pdf (both), Remote_Work_Policy.docx (both). Total time 2.5s.</sub>

**User:** Can I accept a gift from a vendor?

**Assistant:** Yes, you can accept a gift from a vendor as long as its value does not exceed INR 3,000 per occasion. Gifts above this value must be declined or reported to Compliance within 7 days [1].

Sources:
- Code_of_Conduct.md

<sub>Context passages: Code_of_Conduct.md (both). Total time 6.8s.</sub>

---

## Hallucination handling: not in documents

*Demonstrates: Clear 'not found' instead of an invented answer*

**User:** What is the vesting schedule for employee stock options?

**Assistant:** I couldn't find this information in the available company documents. Please contact HR (hr@lumora.example) or the IT Service Desk for help.

**User:** Who is the CEO of Lumora?

**Assistant:** I couldn't find this information in the available company documents. Please contact HR (hr@lumora.example) or the IT Service Desk for help.

<sub>Context passages: Employee_Handbook.pdf (both), Company_FAQ.txt (both), Code_of_Conduct.md (vector), Code_of_Conduct.md (both). Total time 4.4s.</sub>

---

## Partially answerable

*Demonstrates: Answers the covered part and flags the missing part*

**User:** What is the per diem for international travel and is there a relocation bonus?

*Split into separate questions, each searched separately:*
1. What is the per diem for international travel?
2. Is there a relocation bonus?

**Assistant:** 1. The per diem for international travel is USD 75 per day [1].

2. I couldn't find this information in the available company documents. Please contact HR (hr@lumora.example) or the IT Service Desk for help.

Sources:
- Travel_and_Expense_Policy.docx

<sub>Context passages: Travel_and_Expense_Policy.docx (both), Travel_and_Expense_Policy.docx (both). Total time 3.1s.</sub>

---
