<div align="center">

# 🛒 E-commerce Team Project

**A full-featured, modular e-commerce web application built with Django.**

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-Web%20Framework-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](#-contributing)
[![Made with ❤️ by Team](https://img.shields.io/badge/Made%20with-%E2%9D%A4-red)](#-team)

[Features](#-features) • [Tech Stack](#-tech-stack) • [Getting Started](#-getting-started) • [Project Structure](#-project-structure) • [Contributing](#-contributing) • [Team](#-team)

</div>

---

## 📖 About

**E-commerce Team Project** is a collaborative online shopping platform where customers can browse products, manage a cart, place orders and pay online, while admins manage everything from a dedicated dashboard.

The codebase is split into small, focused Django apps (accounts, catalog, cart, orders, payments, dashboard), which keeps the project easy to understand, maintain and extend as a team.

---

## ✨ Features

### 🛍️ For Customers
- 🔐 User registration, login and profile management
- 🗂️ Browse products by category with a clean catalog
- 🔎 Product detail pages
- 🛒 Add to cart, update quantity, remove items
- 📦 Place orders and track order history
- 💳 Secure checkout with Cash on Delivery or online payment (SSLCommerz Sandbox)
- 🚚 Order tracking: Pending → Confirmed → Processing → Shipped → Delivered

### 🧑‍💼 For Admins
- 📊 Dashboard to oversee the store
- ➕ Add, edit and delete products and categories
- 📋 View and manage customer orders
- 💰 Monitor payments

### ⚙️ General
- 🧩 Modular app-based architecture
- 🔑 Environment-based configuration (`.env`)
- 📱 Responsive templates

---

## 🧰 Tech Stack

| Layer | Technology |
|-------|------------|
| **Backend** | Python, Django |
| **Frontend** | HTML5, Tailwind CSS, JavaScript (Django Templates) |
| **Database** | SQLite (development) — easily swappable for PostgreSQL |
| **Payments** | Cash on Delivery (COD) and SSLCommerz Sandbox |
| **Config** | `python-dotenv` / `.env` |
| **Version Control** | Git & GitHub |

---

## 📁 Project Structure

```
E-commerce-Team-project/
├── accounts/        # Authentication, user profiles
├── Products/        # Product models & management
├── catalog/         # Product listing, categories, search
├── cart/            # Shopping cart logic
├── orders/          # Order creation & history
├── payments/        # Payment processing
├── dashboard/       # Admin / seller dashboard
├── home/            # Landing page
├── config/          # Project settings & root URLs
├── templates/       # Shared HTML templates
├── static/          # CSS, JS, images
├── manage.py        # Django management script
├── requirements.txt # Python dependencies
├── .env.example     # Sample environment variables
└── LICENSE
```

---

## 🚀 Getting Started

### Prerequisites

- **Python 3.10+**
- **pip** and **virtualenv**
- **Git**

### Installation

**1. Clone the repository**

```bash
git clone https://github.com/sheikh-mahfuz-dev/E-commerce-Team-project.git
cd E-commerce-Team-project
```

**2. Create and activate a virtual environment**

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS / Linux
python3 -m venv venv
source venv/bin/activate
```

**3. Install dependencies**

```bash
pip install -r requirements.txt
```

**4. Configure environment variables**

```bash
# Windows
copy .env.example .env

# macOS / Linux
cp .env.example .env
```

Open `.env` and fill in your values (secret key, debug mode, payment keys, etc.).

**5. Apply database migrations**

```bash
python manage.py makemigrations
python manage.py migrate
```

**6. Create an admin account**

```bash
python manage.py createsuperuser
```

**7. Run the development server**

```bash
python manage.py runserver
```

Now open **http://127.0.0.1:8000/** in your browser 🎉

Admin panel: **http://127.0.0.1:8000/admin/**

---

## 🔑 Environment Variables

Copy `.env.example` to `.env` and update it. Typical values:

| Variable | Description |
|----------|-------------|
| `SECRET_KEY` | Django secret key |
| `DEBUG` | `True` for development, `False` for production |
| `ALLOWED_HOSTS` | Comma-separated list of allowed hosts |
| `SSLC_STORE_ID` | SSLCommerz Sandbox Store ID |
| `SSLC_STORE_PASSWORD` | SSLCommerz Sandbox Store Password |
| `SSLC_SANDBOX` | `True` for sandbox testing |

> ⚠️ **Never commit your real `.env` file.** It is already listed in `.gitignore`.

---

## 🖼️ Screenshots

> Add screenshots of your app here (save images in a `docs/screenshots/` folder).

| Home | Product Page |
|------|--------------|
| ![Home](docs/screenshots/home.png) | ![Product](docs/screenshots/product.png) |

| Cart | Dashboard |
|------|-----------|
| ![Cart](docs/screenshots/cart.png) | ![Dashboard](docs/screenshots/dashboard.png) |

---

## 🗺️ Roadmap

- [x] User authentication
- [x] Product catalog & categories
- [x] Shopping cart
- [x] Orders & payments
- [x] Admin dashboard
- [ ] Product reviews & ratings
- [ ] Wishlist
- [ ] Email notifications
- [ ] REST API
- [ ] Deployment (Docker / cloud)

---

## 🤝 Contributing

Contributions make this project better. To contribute:

1. **Fork** the repository
2. **Create** a feature branch
   ```bash
   git checkout -b feature/your-feature-name
   ```
3. **Commit** your changes
   ```bash
   git commit -m "Add: your feature description"
   ```
4. **Push** to your branch
   ```bash
   git push origin feature/your-feature-name
   ```
5. **Open a Pull Request**

Please keep code clean, follow PEP 8, and test your changes before submitting.

---

## 👥 Team

We are a **10-member team** working on a single repository using a fork-and-pull-request workflow. Every change goes through a Pull Request reviewed by the Team Leader.

| Name | Role | GitHub |
|------|------|--------|
| **Sheikh Mahfuz** | Team Leader, Core, Homepage and DB Monitor | [@sheikh-mahfuz-dev](https://github.com/sheikh-mahfuz-dev) |
| **Fahim** | Accounts and DB Monitor | `@github-username` |
| **Ferdous** | Catalog (Product and Category) | `@github-username` |
| **Zisan** | Product Details | `@github-username` |
| **Mahee** | Shopping Cart | `@github-username` |
| **Farah** | Checkout and Order Creation | `@github-username` |
| **Oman** | Payment (COD + SSLCommerz) | `@github-username` |
| **Noman** | Customer Orders | `@github-username` |
| **Rasel** | Admin Catalog and Admin Dashboard | `@coderrasel` |
| **Borsha** | Templates Monitor and Checkout/Order QA | `@github-username` |

🏫 Developed as a team project at **Mymensingh Polytechnic Institute** — Computer Science & Technology (CST).

---

## 📄 License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.

---

<div align="center">

⭐ **If you like this project, give it a star!** ⭐

Made with ❤️ by the team

</div>
