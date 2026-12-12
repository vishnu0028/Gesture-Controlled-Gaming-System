# Gesture-Controlled Gaming System

A real-time, webcam-based gaming controller that allows users to control existing games using natural hand movements and gestures.

This project uses computer vision and MediaPipe Hands to track hand movements and translate them into dynamic virtual gamepad inputs.

Unlike conventional binary gesture-control systems that rely on simple ON/OFF inputs, this system uses **level-based dynamic controls** to provide continuous and more natural gaming interaction.

## Features

- Real-time hand tracking using MediaPipe Hands.
- Two-hand gesture-based gaming control.
- Left-hand steering control.
- Right-hand throttle and brake control.
- Dynamic, level-based input processing.
- Virtual gamepad emulation.
- Designed to work with existing games that support game controllers.
- Real-time webcam preview and hand tracking visualization.
- Calibration and resume handling.

## Control Mapping

| Hand | Function |
|---|---|
| Left Hand | Steering |
| Right Hand | Throttle and Brake |

The system translates hand movements into continuous controller inputs rather than relying only on predefined binary gestures.

## Technologies Used

- Python
- OpenCV
- MediaPipe Hands
- NumPy
- vgamepad
- Virtual gamepad driver (ViGEmBus)

## System Requirements

- Windows 10 or Windows 11
- Python
- Webcam
- ViGEmBus driver for virtual gamepad support
- Required Python packages
- Working internet connection for initial setup if model files need downloading

## Project Structure

```text
gesture_gamepad/
│
├── models/
│
├── app.py
├── app_two_hands.py
├── controls.py
├── two_hand_controls.py
├── download_model.py
├── resume_gate.py
│
├── test_controls.py
├── test_resume.py
├── test_two_hands.py
│
├── README.md
├── requirements.txt
└── .gitignore
```

Additional configuration and supporting files may be present in the project.

## Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/Gesture-Controlled-Gaming-System.git
```

### 2. Navigate to the Project

```bash
cd Gesture-Controlled-Gaming-System
```

### 3. Create a Virtual Environment

```bash
py -m venv .venv
```

### 4. Install Dependencies

```bash
.venv\Scripts\python.exe -m pip install --upgrade pip
```

```bash
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 5. Install Virtual Gamepad Driver

Install the required ViGEmBus driver for virtual gamepad functionality, if it is not already installed.

### 6. Run the Application

The primary application is the two-hand gesture-controlled gaming system.

Run the following command from the project root directory:

```powershell
.venv\Scripts\python.exe app_two_hands.py --gamepad
```

Make sure your webcam is connected before launching the application.

## How It Works

1. The webcam captures the user's hand movements.
2. MediaPipe Hands detects and tracks hand landmarks.
3. Hand movement information is processed to determine the control inputs.
4. The left hand controls steering.
5. The right hand controls throttle and brake.
6. The processed values are converted into virtual gamepad inputs.
7. Compatible games receive the inputs as controller commands.

## Main Objective

The main objective of this project is to develop an accessible, real-time gesture-based gaming interface that replaces conventional physical controller inputs with natural hand movements.

The use of dynamic, level-based control provides finer input variation and a more flexible interaction mechanism.

## Future Improvements

- Improved gesture calibration.
- Further optimization of tracking performance.
- Additional gesture-based controls.
- Support for more gaming control configurations.

## Author

Developed as a BTech final-year main project.

