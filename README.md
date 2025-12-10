
# 🚀 FastAPI for 3D Human Body Segmentation

## Project Overview

This is a full-stack web application designed for **automated 3D human body segmentation**. The application processes 3D scan data (point clouds) and segments the human body into 6 distinct regions: **Trunk, Left Arm, Right Arm, Left Leg, Right Leg, and Head.**

The project features a **FastAPI** backend for high-performance processing and an **API-driven frontend** built with **React/TypeScript**.

### ✨ Key Features

- **FastAPI Backend:** Provides secure user authentication, job tracking, and high-performance segmentation API endpoints.
- **3D Segmentation:** Utilizes a **PointNet++ (PN2)**-based model to perform segmentation on 3D scan data.
- **Asynchronous Job Processing:** Supports file uploads and handles segmentation tasks asynchronously, allowing users to track job status.
- **File Support:** Accepts input files in `.zip`, `.obj`, `.ply`, and `.pth` formats.
- **Dockerized Environment:** Uses Docker Compose for easy and consistent setup across development environments.

### ⚠️ Input Requirements

To ensure accurate segmentation, input scans must meet the following criteria:

- **Posture:** Standing **"A" posture**.
- **Orientation:** Facing forward toward the **z-axis positive direction**.

---

## 🛠️ Technology Stack

| Component            | Technology                       | Description                                                                  |
| :------------------- | :------------------------------- | :--------------------------------------------------------------------------- |
| **Backend**          | Python, FastAPI, Pydantic        | High-performance API framework for core logic and job management.            |
| **Segmentation**     | PyTorch, PyTorch-Geometric (PyG) | Deep learning framework for the 3D segmentation model.                       |
| **Frontend**         | React, TypeScript, Vite          | Modern, component-based user interface.                                      |
| **Database**         | PostgreSQL                       | Persistent storage for user and job data, managed by **Alembic** migrations. |
| **Containerization** | Docker, Docker Compose           | Simplified setup and environment parity for all developers.                  |

---

## ⚙️ Getting Started

This project uses Docker to manage the required **PostgreSQL database instance** while running the **Backend** (FastAPI) and **Frontend** (React) locally on your system.

### Prerequisites

- **Docker** and **Docker Compose** (to run the database).
- **Python 3.10+** (for the Backend).
- **Node.js / npm** (for the Frontend).

### 1. Database Setup (Docker)

1.  **Clone the repository:**
    ```bash
    git clone [https://github.com/ElijahZh/FastAPI-for-3D-Human-Body-Segmentation.git]
    cd fastapi_seg
    ```
2.  **Configure Environment Secrets:**

    - Copy the template to create your local environment file:
      ```bash
      cp .env_template.env .env
      ```
    - Open the new **`.env`** file and fill in all required values, ensuring the `POSTGRES_...` variables match the configuration used by the database container.

3.  **Start the Database Service:**
    ```bash
    docker-compose up -d
    ```
    This command will start the PostgreSQL container in the background, making the database available to your locally running FastAPI application.

### 2. Obtain Segmentation Dependencies (Critical)

Since large model files and certain dependencies were excluded from Git, you must manually acquire them **before** running the backend.

- **Proprietary Module:** The package directory for `pointops` must be downloaded and install at here:
  - **Destination:** `backend/app/seg/pointops/` 
  - **Link:** https://github.com/Pointcept/Pointcept/tree/main/libs/pointops
- **Trained Checkpoint:** The large trained model file must be placed here:
  - **Destination:** `backend/app/seg/checkpoint/pn2.pth.tar`

### 3. Backend Setup (Python)

1.  **Create and activate a virtual environment:**
    ```bash
    python -m venv .venv
    source .venv/bin/activate
    ```
2.  **Install Base Requirements:**
    ```bash
    pip install -r requirements.txt
    ```
3.  **Install Complex Dependencies:**
    You must manually install PyTorch, PyTorch-Geometric (PyG), and associated libraries. Refer to the official installation guides:

    - PyTorch: `https://pytorch.org/get-started/locally/`
    - PyTorch-Geometric (PyG): `https://pytorch-geometric.readthedocs.io/en/latest/install/installation.html`
    - `timm` (If used): `https://huggingface.co/docs/timm/en/installation`
    - `torch_scatter`: `https://github.com/rusty1s/pytorch_scatter`

4.  **Run Migrations:**
    Ensure your database schema is up-to-date by running Alembic migrations.

    ```bash
    alembic upgrade head
    ```

5.  **Run the Backend:**
    ```bash
    uvicorn backend.app.main:app --reload
    ```
    Access API docs at `http://127.0.0.1:8000/docs`.

### 4. Frontend Setup (React)

1.  **Navigate to the frontend directory:**
    ```bash
    cd frontend
    ```
2.  **Install Node dependencies:**
    ```bash
    npm install
    ```
3.  **Run the Frontend:**
    ```bash
    npm run dev
    ```
    Access the frontend at `http://localhost:5173`.

| Service            | Address                    | Purpose                                    |
| ------------------ | -------------------------- | ------------------------------------------ |
| Frontend           | http://localhost:5173      | The main web application.                  |
| Backend API        | http://localhost:8000      | The core FastAPI service.                  |
| API Docs (Swagger) | http://localhost:8000/docs | Interactive documentation for API testing. |
