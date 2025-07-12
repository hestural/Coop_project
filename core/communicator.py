class SignalCommunicator:
    def __init__(self):
        pass  # Initialize serial/socket later

    def send_potential_signal(self, port_id, waveform_data):
        # Stub to send signal to device
        print(f"Sending to port {port_id} with waveform {waveform_data}")

    def receive_data(self):
        # Stub for receiving signal
        return [0.1, 0.15, 0.2, 0.25, 0.2]  # Replace with real input
