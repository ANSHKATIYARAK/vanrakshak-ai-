# Demo video script (about 2.5 minutes)

**Setup:** start the backend and dashboard (see README), open `http://localhost:3000`, and record at 1920×1080.

**1. Problem (0:00–0:20)**
> "Illegal logging is usually discovered days later on patrol. VanRakshak-X puts low-cost sensor nodes on trees and alerts forest officials while the cutting is happening."

**2. Command center (0:20–0:50).** On **Operations**, click *Tilt 90°* and then *Shake board* in the presentation assistant.
> "Each node reports trunk tilt, vibration and sound. When a rule fires, the alert says exactly which reading crossed which limit, so an officer knows why they are being called."

**3. The AI detector (0:50–1:50).** Open **AI Acoustic Assistant**. Click a **Chainsaw** recording, then **Rain**, **Wind** and **Chirping birds**.
> "These are real field recordings the model has never heard. It recognises the chainsaw, and ignores rain, wind and birds, the everyday forest sounds that cause false alarms. When it detects logging, it raises an alert with its probability on the main screen."

Optionally, enable the laptop mic and play a chainsaw sound from a phone.

**4. Honest numbers (1:50–2:30)**
> "On the standard ESC-50 benchmark, the model detects 82% of chainsaws with a 2.3% false-alarm rate. The next step is a pilot that collects recordings from Tamil Nadu forests to tune it for local conditions."
