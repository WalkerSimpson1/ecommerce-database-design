# eBay-Style Marketplace Database

![E-R Model](diagrams/er_model.png)

ST207 (Databases) Assessment 1, LSE, Autumn 2026.

The brief was to design and build an e-commerce database: E-R model, relational model, DDL, data loading, three SQL use cases and two triggers.

I sold most of my Pokemon card collection on eBay before university, so I designed an eBay style marketplace. Auction, buy-now and best offer listings let me use EE-R specializations for more than just box-ticking.

**What I did:**
- E-R and relational models in ERDPlus (3 specializations, weak Bid entity, recursive counter-offers)
- SQLite database with 14 tables, views for derived attributes, and CHECK constraints
- Synthetic data (500 users, 1,000 listings, 2,419 bids) with 21 planted edge cases, plus consistency checks
- Three use cases using CTEs, window functions and WITH RECURSIVE: buyer journey/RFM segmentation, seller performance, and auction/offer behaviour
- Triggers for stock availability and valid bids, with pass/fail tests

**See [report.pdf](./report.pdf) for all design decisions, assumptions and results.**

Note: files were renamed after submission, so paths in the report use the old names (e.g. `68648_question_3_DDL_Statements.sql` is now `sql_statements/create_tables.sql`). Data generation was done with Claude; the chat log is in [data_generation/ai_chat_log.pdf](./data_generation/ai_chat_log.pdf).
