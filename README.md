# SmartShop Management System

A Django-based retail shop management system for water, juices, biscuits, soft drinks, sweets and other products.

## Features
- Dashboard
- Product and category management
- Stock tracking
- Low-stock alerts
- Sales/POS
- Automatic stock deduction
- Profit calculation
- Customers and credit sales
- Suppliers
- Expenses
- Printable receipts
- Django admin

## Installation

1. Create a virtual environment:

   Windows:
   `python -m venv venv`
   `venv\Scripts\activate`

2. Install dependencies:

   `pip install -r requirements.txt`

3. Create database tables:

   `python manage.py makemigrations`
   `python manage.py migrate`

4. Create an administrator:

   `python manage.py createsuperuser`

5. Start the server:

   `python manage.py runserver`

6. Open:

   `http://127.0.0.1:8000/`

Use the superuser account to log in.

## First setup

Create categories such as:
- Water
- Juices
- Soft Drinks
- Biscuits
- Sweets
- Snacks
- Energy Drinks
- Other

Then add suppliers and products before making sales.

## Important

Change `SECRET_KEY`, configure `ALLOWED_HOSTS`, turn off `DEBUG`, and use a production database before deploying publicly.
