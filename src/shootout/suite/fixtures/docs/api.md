# Internal HTTP API

The order API lives at /orders/{id} and returns the status and line items of one order.
Order ids are the letter A followed by three digits, such as A100.
The inventory API lives at /inventory/{sku} and returns units on hand per warehouse.
Exchange rates from EUR to other currencies are published at /rates.
