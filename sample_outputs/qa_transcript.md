# Sample Q&A transcript

Generated 2026-12-17 01:16 with LLM `openai/gpt-4o-mini`, embeddings `sentence-transformers/all-MiniLM-L6-v2`, reranker `cross-encoder/ms-marco-MiniLM-L-6-v2` on Windows.

## Memory: follow-up questions about leave

*Demonstrates: Conversation memory and question rewriting*

**User:** What is the leave policy for annual leave?

**Assistant:** Full-time employees are entitled to 24 days of paid annual leave per leave year. Key points of the annual leave policy include:

- Annual leave of more than 3 consecutive working days must be requested in PeopleHub at least 7 calendar days in advance.
- Requests for 3 days or fewer should be submitted at least 2 working days in advance.
- Managers should respond to leave requests within 3 working days.
- Managers may decline or reschedule leave during declared business-critical periods, such as quarter-end close for Finance, but must offer alternative dates [1].

Sources:
- Leave_Policy.pdf (p. 1)

<sub>Context passages: Leave_Policy.pdf (both), Leave_Policy.pdf (both), Leave_Policy.pdf (both), Leave_Policy.pdf (both). Total time 2.9s.</sub>

**User:** What about carry-forward?

*Rewritten for search:* What is the carry-forward rule for annual leave?

**Assistant:** Employees may carry forward a maximum of 10 days of unused annual leave into the next leave year. Key points of the carry-forward rule include:

- Carried-forward leave must be used by 31 March of the following year; any unused days lapse automatically after that date.
- Unused annual leave above the 10-day limit lapses on 31 December unless an exception is approved by the Head of People Operations due to business reasons.
- Carry-forward is applied automatically in PeopleHub on 1 January [1].

Sources:
- Leave_Policy.pdf (p. 1)

<sub>Context passages: Leave_Policy.pdf (both), Leave_Policy.pdf (both), Leave_Policy.pdf (both), Leave_Policy.pdf (both). Total time 4.3s.</sub>

**User:** And what happens to those days if I resign?

*Rewritten for search:* What happens to unused annual leave days if I resign?

**Assistant:** Upon resignation or termination, up to 15 days of accrued but unused annual leave is paid out at the employee's basic salary rate. It's important to note that carried-forward days count towards this 15-day encashment limit [1].

Sources:
- Leave_Policy.pdf (p. 1)

<sub>Context passages: Leave_Policy.pdf (both), Leave_Policy.pdf (both), Leave_Policy.pdf (both), Leave_Policy.pdf (both). Total time 3.1s.</sub>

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

<sub>Context passages: Travel_and_Expense_Policy.docx (both). Total time 2.8s.</sub>

**User:** What did I ask you before?

*Routed to conversation history (no document search).*

**Assistant:** You asked about the number of days of sick leave you get and the hotel limit in tier-1 cities. I provided the information that employees receive 12 days of paid sick leave per leave year and that the hotel limit per night in tier-1 cities is INR 8,000. If you have more questions, feel free to ask!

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

<sub>Context passages: Travel_and_Expense_Policy.docx (both), Travel_and_Expense_Policy.docx (both). Total time 3.1s.</sub>

---

## Semantic search: different wording

*Demonstrates: Vector search finding 'paternity leave' from 'new dads'*

**User:** How much time off do new dads get when their baby is born?

**Assistant:** New dads receive 10 working days of paid paternity leave, which must be taken within 6 months of the child's birth or adoption [1].

Sources:
- Leave_Policy.pdf (p. 2)

<sub>Context passages: Leave_Policy.pdf (vector). Total time 2.4s.</sub>

---

## Multi-source answer

*Demonstrates: Citations from more than one document*

**User:** My VPN isn't working. What should I do, and what are the VPN rules?

**Assistant:** To resolve your VPN issue, you should:

- Use the self-service reset at password.lumora.example.
- If the VPN still fails, contact the IT Service Desk at extension 4357 or itsupport@lumora.example. The Service Desk is available 8:00 to 22:00 on weekdays [1].

Regarding VPN rules:

- Access to internal systems from outside the office requires the GlobalProtect VPN [3].
- Public Wi-Fi may only be used with the VPN connected [3].
- Employees must follow the IT and Information Security Policy, which includes the use of the VPN [2].

Sources:
- Company_FAQ.txt
- IT_Security_Policy.docx
- Remote_Work_Policy.docx

<sub>Context passages: Company_FAQ.txt (both), Remote_Work_Policy.docx (both), IT_Security_Policy.docx (both). Total time 3.4s.</sub>

---

## Topic switch inside a conversation

*Demonstrates: Memory does not drag an old topic into a new question*

**User:** How many days a week can I work from home?

**Assistant:** Employees may work from home up to 2 days per week [1].

Sources:
- Remote_Work_Policy.docx

<sub>Context passages: Remote_Work_Policy.docx (both), Remote_Work_Policy.docx (both), Employee_Handbook.pdf (both), Remote_Work_Policy.docx (both). Total time 2.4s.</sub>

**User:** Can I accept a gift from a vendor?

**Assistant:** Yes, you can accept a gift from a vendor as long as its value does not exceed INR 3,000 per occasion. Gifts above this value must be declined or reported to Compliance within 7 days [1].

Sources:
- Code_of_Conduct.md

<sub>Context passages: Code_of_Conduct.md (both). Total time 2.8s.</sub>

---

## Hallucination handling: not in documents

*Demonstrates: Clear 'not found' instead of an invented answer*

**User:** What is the vesting schedule for employee stock options?

**Assistant:** I couldn't find this information in the available company documents. Please contact HR (hr@lumora.example) or the IT Service Desk for help.

**User:** Who is the CEO of Lumora?

**Assistant:** I couldn't find this information in the available company documents. Please contact HR (hr@lumora.example) or the IT Service Desk for help.

<sub>Context passages: Employee_Handbook.pdf (both), Company_FAQ.txt (both), Code_of_Conduct.md (vector), Code_of_Conduct.md (both). Total time 3.1s.</sub>

---

## Partially answerable

*Demonstrates: Answers the covered part and flags the missing part*

**User:** What is the per diem for international travel and is there a relocation bonus?

**Assistant:** The per diem for international travel is USD 75 per day [1]. The available documents do not mention a relocation bonus.

Sources:
- Travel_and_Expense_Policy.docx

<sub>Context passages: Travel_and_Expense_Policy.docx (both). Total time 2.2s.</sub>

---
