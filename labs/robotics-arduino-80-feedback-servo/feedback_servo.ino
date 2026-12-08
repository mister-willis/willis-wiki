#include <Servo.h>

const int SERVO_PIN = 9;
const int FEEDBACK_PIN = A0;
Servo shackleServo;

int readFeedback() {
  int total = 0;
  for (int i = 0; i < 8; i++) {
    total = total + analogRead(FEEDBACK_PIN);
    delay(2);
  }
  return total / 8;
}

void moveAndRead(int angle) {
  shackleServo.write(angle);
  delay(700);
  Serial.print("Command: ");
  Serial.print(angle);
  Serial.print("  Feedback: ");
  Serial.println(readFeedback());
}

void setup() {
  Serial.begin(9600);
  shackleServo.attach(SERVO_PIN, 1000, 2000);
  moveAndRead(90);
  moveAndRead(60);
  moveAndRead(120);
  moveAndRead(90);
}

void loop() {
}
