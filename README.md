# Restaurant Automation

A Python Streamlit app that aims to automate to help restaurant employees coordinate activities and improve services, as well as allowing management to track business growth and make decisions based on the records of the business. 
This program provides a digital interface for seating guests, taking orders, and billing guests, sending orders to the kitchen via a queue, staff management, and much more.

**Project by Group 3: Caleb, O'Jhun, Muni, Sapana, Sonik**

---

## AI Usage Disclosure

This README was not generated with any form of Generative AI (ChatGPT, Claude, Gemini, etc.)

Many parts of the program were generated with Generative AI, as we did not have the technical knowledge of Python to be able to efficiently and correctly solve issues, such as using Databases with Python, test configurations, as well as important bugfixes before release.

Not ALL code was generated with AI, however.

Classes and methods generated with AI are disclosed through comments at the beginning of a file for classes, or within the docstring for methods.

Given more time, more resources, and more technical knowledge, we would have loved to be able to program this project entirely from scratch without the use of any form of AI.

---

## Getting Started

1. Clone the repo in a terminal window. Cloning via HTTPS or SSH is entirely up to user preference, although HTTPS is simpler with not having to configure SSH keys.
    ```
   git clone https://github.com/cmohan07/COSC-3506-group-project.git
   cd COSC-3506-group-project
   ```
2. Create a virtual environment for Python.
    ```
    python -m venv .venv
    Linux/MacOS: source .venv/bin/activate
    Windows: .venv/Scripts/activate
    ```
3. Install dependencies from requirements. Program will not work without this step!
    ```
   pip install -r requirements.txt
   ```
4. Run the app with Streamlit. Once this command is run, a window will open in your default browser.
    ```
   streamlit run app.py
   ```
   
Important: On first run, the app creates a `restaurant.db` file. If you would like to run the program multiple times, we recommend deleting the db file so that any stale data will be erased on the next run.

Initially, only demo accounts provided with the program are available for use. If you would like to create an account for yourself in the system, do the following:
- Login to the dummy (demo) manager account
- Go to the sidebar and click `Employees`
- Go to `create profile` and fill out the fields with whatever information you desire.
- Click on `save profile`
- Log out of the system and log back in with the info you previously entered.

---

## Running Tests

To test the program to see if it succeeds, run the following:
```
python -m pytest
```

Tests are located in `testing/` and use a fake clock to simulate important time-based features that run instantly, like idle timeout

---

## Requirements

To use this program, you are expected to have:
- Python 3.14 or newer
- Packages listed in `requirements.txt`. Downloadable with `pip install -r requirements.txt`

---

## Employee Roles Overview

In the program, users can have different roles. One user can **only** have 1 role.

Different roles are able to do actions in the restaurant specific to their role, and access is modifiable by the manager user.

| **Role** | **Role Priviliges**                                                                                                                                                                                          |
|----------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Manager  | The highest level of command in the restaurant. Create and edit employee profiles, restrict waiter activities, view sales/revenue/popular-item/hours reports, track who is logged in and what they are doing |
| Host     | See the floor, assign waiters to Ready tables, assign busboys to Dirty tables, vacate empty tables                                                                                                           |
| Waiter   | View their assigned table, add items to the tab, collect ready food and mark it served, create and settle the bill                                                                                           |
| Busboy   | Clean an assigned Dirty table and mark it Ready                                                                                                                                                              |
| Cook     | View the FIFO kitchen queue and dequeue items that are finished cooking                                                                                                                                      |

---

## Business Rules

For the sake of the project, the restaurant must follow these rules:
- A table moves **Ready → Occupied → Dirty → Ready**.
- A waiter can only be assigned to a **Ready** table, and only one table at a time.
- A busboy can only be assigned to a **Dirty** table, and then marks it Ready.
- A table cannot become Dirty until its tab is paid.
- Identical items in the queue are condensed, for example `Burger (2)`.
- Three failed logins lock the account for 5 minutes. After 10 idle minutes the user must log in again.
- Screens refresh every 3 seconds so notifications and queue changes appear without a manual reload.
 
