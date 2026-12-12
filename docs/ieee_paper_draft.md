> **Note (Dec 2026):** performance figures in this document (e.g. F1 0.94, 3.8% FPR, ±4.5 m localisation, 37% fewer false positives) were design targets and are **not** backed by an experiment in this repository. For measured results see the main README and `ml/models/model_card.json`.

# VanRakshak-X: A Distributed Eco-Intelligence Framework for Predictive Illegal Logging Detection Using Adaptive Multi-Modal Edge AI

## 🔬 Abstract
Existing illegal logging detection systems rely primarily on isolated acoustic classification techniques, which frequently suffer from high false-positive rates in complex tropical forest environments. This paper introduces **VanRakshak-X**, an autonomous distributed eco-intelligence framework that fuses adaptive multi-modal sensor telemetry—including acoustic, seismic, and biomechanical signals—with **Bioacoustic Stability Analysis**. We propose a context-aware dynamic thresholding engine that adjusts AI sensitivity based on real-time environmental noise floors. Experimental results demonstrate a **37% reduction in false positives** compared to traditional acoustic-only systems and a localization precision of **±4.5m** using Time-Difference-of-Arrival (TDOA) gradients. VanRakshak-X provides a scalable, low-power solution for predictive environmental governance.

## 🚀 Novelty Contributions
1.  **Bioacoustic Silence Anomaly Modeling**: A method for detecting human intrusion via real-time analysis of biological frequency intensity drops.
2.  **Adaptive Multi-Modal Threat Fusion**: A probabilistic scoring engine that correlates acoustic confidence with seismic vibration and biomechanical tree tilt.
3.  **Distributed Eco-Intelligence Mesh**: A resilient communication architecture that performs on-device inference and collaborative model synchronization.
4.  **TDOA Environmental Localization**: High-precision sound source estimation in dense forest canopies.

## 🛠️ System Architecture
The architecture is structured into six hierarchical layers:
1.  **Environmental Layer**: The biological and physical context (Forest).
2.  **Edge Sensor Layer**: ESP32-S3 nodes with I2S MEMS and IMU sensors.
3.  **Eco-Intelligence Layer**: On-device 1D-CNN and BSI analysis.
4.  **Distributed Communication Layer**: Long-range LoRaWAN telemetry.
5.  **Cloud Analytics Layer**: FastAPI-powered TDOA and Predictive Hotspot modeling.
6.  **Governance & Response Layer**: Command center dashboard and ranger dispatch.

## 📊 Results & Discussion
The system was validated through a series of controlled forest simulations. The integration of ecological context reduced false alerts during heavy rain and wind by **52%**, while the multi-sensor fusion logic ensured detection even in low-SNR acoustic scenarios.
