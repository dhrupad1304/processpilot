# watsonx Assistant setup

This connects watsonx Assistant to the same API as Orchestrate, using a custom extension. Menu names can change, so
follow the current IBM docs if yours look different.

First deploy the API and run the export command from the main README.

## 1. Add the extension
1. Open **Integrations**, then **Extensions**, then **Build custom extension**.
2. Upload `orchestrate/user_assist_openapi.json`. Never upload the `agent_assist` file to a customer-facing assistant.
3. Add the extension to the draft environment. Choose API key authentication and enter your `CUSTOMER_API_KEY`.

## 2. Create three actions

**Request a refund.** Example phrases: "I want a refund", "My item is broken", "Return my order"

| Step | Assistant says | Save as |
|---|---|---|
| 1 | What is your order number? It looks like ORD-1001. | free text `order_id` |
| 2 | Which email address did you use for the order? | free text `email` |
| 3 | What went wrong with the order? | free text `message` |
| 4 | Call `submit_refund_request` with the three values | |
| 5, if the call succeeded | Your case is `case_id`. Status: `status`. `explanation` | |
| 6, if it failed | I could not find an order with those details. Please check them and try again. | |

**Check my refund.** Ask for the case number and email, then call `get_refund_status`. Show `status` and `explanation`.

**Refund policy question.** Ask for the question, then call `ask_refund_policy`. Show `answer` and `policy_section`.

## 3. Test in Preview

| Input | Expected status |
|---|---|
| ORD-1001, asha@example.com, "It arrived with a cracked case" | approved |
| ORD-1002, ravi@example.com, "It is broken" | pending_review (above INR 5,000) |
| ORD-1003, meera@example.com, "I changed my mind" | rejected (after 14 days) |
| ORD-1001, wrong@example.com, anything | the failure message |

Take a screenshot of each result for your README.
