# HamsterPetShop — Inventory Management System

> HARVEY DACILLO
> 
> A desktop inventory and sales tracking application built with Python and PyQt5, powered by MySQL.
> Designed for small businesses with a focus on clean UI, robust transactions, and real-time activity logging.

---

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Tech Stack](#tech-stack)
- [Requirements](#requirements)
- [Installation](#installation)
- [First Time Setup](#first-time-setup)
- [Running the App](#running-the-app)
- [Default Credentials](#default-credentials)
- [Project Structure](#project-structure)

---

## Overview

HamsterPetShop is a professional desktop application for managing a pet shop inventory. It features a modern, dark-themed UI (with light mode toggle), real-time sales metrics, messaging between users, and a secure wallet system for customers.

The system uses a MySQL backend with stored procedures and triggers to ensure data integrity and transaction safety.

---

## Features

### Dashboard & Analytics
- **Live KPI cards** — Real-time tracking of Stocks, Sales, and Revenue with animated sparklines.
- **Revenue Distribution** — Visual breakdown of revenue by product category.
- **Activity Monitoring** — Recent transactions feed and low-stock alerts.

### Inventory Management
- **Product Catalog** — Grid view with high-quality image support and categorization.
- **Stock Control** — Automatic stock deduction upon order approval.
- **Product Management** — Add, edit, and delete products with activity logging.

### Sales & Wallet
- **Transactional Safety** — Orders are placed as 'Pending' and require admin approval.
- **Wallet System** — Customers can 'Cash-in' and pay for orders using their wallet balance.
- **Messaging** — Built-in chat system for communication between admins and customers.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Language | Python 3.10+ |
| UI Framework | PyQt5 |
| Database | MySQL 8.0+ |
| Image Processing | Pillow (PIL) |
| Transaction Safety | MySQL Stored Procedures & Triggers |

---

## Requirements

Ensure you have the following installed on your system:
- **Python 3.10 or higher**
- **MySQL Server** (local or remote)

---

## Installation

**1. Extract the project**
Ensure you have all files in a folder (e.g., `Inventory System`).

**2. Install dependencies**
Run the following command in your terminal:

```bash
pip install -r requirements.txt
```

---

## First Time Setup

Before running the application, you need to initialize the database:

1. **Configure Database**: Open `config.json` and enter your MySQL credentials (host, user, password).
2. **Run Setup Script**: This will create the database and all necessary tables/procedures.

```bash
python setup_db.py
```

*Note: If `setup_db.py` fails due to permissions, you can manually run `database/mysql_setup.sql` in your MySQL Workbench or command-line client.*

---

## Running the App

Simply run the entry point script:

```bash
python app_manager.py
```

---

## Default Credentials

| Role | Username | Password |
|---|---|---|
| **Admin** | `admin` | `admin123` |

---

## Project Structure

```
Inventory System/
├── app_manager.py       # Main Entry Point
├── dashboard.py         # Main Layout & Dashboard logic
├── styles.py            # Global Theme & Styles
├── requirements.txt     # Python Dependencies
├── config.json          # Database Configuration
├── setup_db.py          # Database Initialization Script
│
├── database/
│   ├── database.py      # Database API & Helper functions
│   ├── db_connection.py # Singleton Connection Manager
│   └── mysql_setup.sql  # SQL Schema & Stored Procedures
│
└── assets/
    ├── icons/           # UI Icons
    ├── images/          # Product & UI Images
    └── ui/              # Window-specific UI files (Login, Add Product, etc.)
```

---

*Built with PyQt5 · MySQL · Python · Harvey Dacillo*
