# KYC & Claims GenAI System

A robust and secure platform for automated Know Your Customer (KYC) verification and intelligent insurance claims processing, powered by advanced Generative AI and Computer Vision.

## 🚀 Overview

This project integrates modern web technologies with state-of-the-art AI models to streamline identity verification and claims management. It features a secure ID verification process, liveness detection via video, and an AI-driven engine for evaluating insurance claims.

## ✨ Key Features

### 🔐 Identity Verification (KYC)
- **ID Document Scanning**: Extracts and verifies data from government-issued IDs.
- **Biometric Matching**: Compares ID photos with live video feeds to ensure identity consistency.
- **Liveness Detection**: Prevents spoofing attacks using video analysis.

### 📋 Insurance Claims Processing
- **Automated Evaluation**: Uses AI to analyze claim details and damage descriptions.
- **Damage Assessment**: Processes images and constats to estimate damage severity and costs.
- **Decision Support**: Provides reasoning and recommendations for claim approval or rejection.

### 🛠️ Technical Highlights
- **Real-time Processing**: Fast and efficient handling of user uploads and verification requests.
- **Secure Data Handling**: Ensures sensitive user data (IDs, videos) is processed securely.
- **Modern UI/UX**: A responsive and intuitive interface built with React and Tailwind CSS.

## 🏗️ Tech Stack

### Frontend
- **Framework**: [React](https://react.dev/) (v19)
- **Build Tool**: [Vite](https://vitejs.dev/)
- **Styling**: [Tailwind CSS](https://tailwindcss.com/) (v4), [Lucide React](https://lucide.dev/) (Icons)
- **State/Routing**: React Router DOM (v7)
- **HTTP Client**: Axios
- **Motion**: Framer Motion

### Backend
- **Framework**: [FastAPI](https://fastapi.tiangolo.com/) (Python)
- **Database**: SQLite (via SQLAlchemy)
- **AI/ML**: Custom models for ID verification and claims analysis (details in `report/`)

## 📂 Project Structure

```bash
GenAI/
├── backend/            # FastAPI server and business logic
│   ├── api/            # API route definitions
│   ├── services/       # Core logic (KYC, Claims, AI)
│   ├── models.py       # Database schemas
│   └── main.py         # Application entry point
├── frontend/           # React application
│   ├── src/
│   │   ├── components/ # Reusable UI components
│   │   ├── pages/      # Application views
│   │   └── services/   # Frontend API integration
├── report/             # Project documentation and diagrams
└── run_app.sh          # One-click startup script
```

## 🚀 Getting Started

### Prerequisites
- **Operating System**: Linux/MacOS (Windows via WSL)
- **Conda**: Installed and initialized
- **Node.js**: Installed (for frontend dependencies)

### Installation

1.  **Clone the repository:**
    ```bash
    git clone <repository-url>
    cd GenAI
    ```

2.  **Set up the environment:**
    Ensure you have the `mlgpu` conda environment created with the necessary Python dependencies.

3.  **Install Frontend Dependencies:**
    ```bash
    cd frontend
    npm install
    cd ..
    ```

### Running the Application

Start both the backend and frontend servers with a single command:

```bash
./run_app.sh
```

- **Backend API**: [http://localhost:8000](http://localhost:8000)
- **Frontend App**: [http://localhost:5173](http://localhost:5173)

## 📝 Usage

1.  **KYC Verification**: Navigate to the registration page, upload your ID, and record a short video to verify your identity.
2.  **Submit a Claim**: Once verified, log in to submit insurance claims with photos and descriptions.
3.  **Admin Review**: Administrators can review flagged claims and verification statuses via the backend API or admin panel (if configured).

## 📄 License
[Your License Here]
