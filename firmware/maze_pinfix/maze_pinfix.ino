// Line-maze robot, ported to pin map v1 (see robot_basics.ino).
//   Sensors: S1 (RIGHT) = A0 ... S5 (LEFT) = A4. In code, index 0 = S1 (right), index 4 = S5 (left).
//   Line position: 0 = under S1 (right), 4000 = under S5 (left), 2000 = centre.
//   Motors: ENA D5, IN1 D6, IN2 D7 (left); IN3 D8, IN4 D9, ENB D10 (right).

#define ENA 5   // left motor speed (PWM)
#define IN1 6   // left motor direction
#define IN2 7   // left motor direction
#define IN3 8   // right motor direction
#define IN4 9   // right motor direction
#define ENB 10  // right motor speed (PWM)

// START switch (the logic switch module). Pin 8 is IN3, so it cannot be used.
// D2 is free in pin map v1. Change this one line if the wire goes elsewhere.
#define BUTTON_PIN 2

#define MAX_PATH 100
#define numSensors 5
#define numSamplesPerSensor 4
int pins[numSensors] = { A0, A1, A2, A3, A4 };   // index 0 = S1 (right) ... index 4 = S5 (left)
int Max[numSensors] = { 700, 700, 700, 700, 700 };
int Min[numSensors] = { 300, 300, 300, 300, 300 };
long F[numSensors];

int Background = 0, last_value = 0;
int Error, Last_Error, Integral, LeftMotor, RightMotor, PowerMotor, Position;

char path[MAX_PATH], shortPATH[MAX_PATH];
int pathLength = 0, shortPathLength = 0;

bool w(int pin) { if (analogRead(pins[pin]) > 500) return true; return false; }
bool b(int pin) { if (analogRead(pins[pin]) < 500) return true; return false; }

void initt() {
  Serial.begin(9600);
  pinMode(ENA, OUTPUT);
  pinMode(IN1, OUTPUT);
  pinMode(IN2, OUTPUT);
  pinMode(ENB, OUTPUT);
  pinMode(IN3, OUTPUT);
  pinMode(IN4, OUTPUT);
  pinMode(BUTTON_PIN, INPUT_PULLUP);   // switch pulls the pin to GND when pressed
}

void waitForButton() {
  while (digitalRead(BUTTON_PIN) == HIGH) { }   // do nothing until the switch goes LOW
  delay(50);                                     // short wait so one press counts once
}

void setup() {
  initt();

  // viewSerial();
  // viewReadLineSerial();

  waitForButton();   // start when the switch is pressed (replaces the old 3 s delay)

  scanMaze();

  delay(5000);

  RunMazePATH();
}

void loop() {
  move(0, 0, 0);
}

void AddPATH(char dir) {
  if (pathLength < MAX_PATH) {
    path[pathLength] = dir;
    pathLength++;
  }
}

void Cal_LSRB_ALGORITHM() {
  shortPathLength = 0;
  for (int i = 0; i < pathLength; i++) {
    shortPATH[shortPathLength++] = path[i];
    if (shortPathLength >= 3) {
      char a = shortPATH[shortPathLength - 3];
      char b = shortPATH[shortPathLength - 2];
      char c = shortPATH[shortPathLength - 1];
      char newPath = 0;

      if (a == 'L' && b == 'B' && c == 'L') newPath = 'F';
      else if (a == 'L' && b == 'B' && c == 'F') newPath = 'R';
      else if (a == 'L' && b == 'B' && c == 'R') newPath = 'B';
      else if (a == 'F' && b == 'B' && c == 'L') newPath = 'R';
      else if (a == 'F' && b == 'B' && c == 'F') newPath = 'B';
      else if (a == 'F' && b == 'B' && c == 'R') newPath = 'L';
      else if (a == 'R' && b == 'B' && c == 'L') newPath = 'B';
      else if (a == 'R' && b == 'B' && c == 'F') newPath = 'L';
      else if (a == 'R' && b == 'B' && c == 'R') newPath = 'F';

      if (newPath != 0) { shortPathLength -= 3; shortPATH[shortPathLength++] = newPath; }
    }
  }
}

void scanMaze() {
  while (true) {
    if ((b(0) && b(1)) || (b(3) && b(4))) {
      // left side black (S4+S5 black, S1+S2 white): turn left
      if (b(4) && b(3) && w(1) && w(0)) { LL(30); AddPATH('L'); }
      else if (b(0) && b(4)) {
        FF(60);
        if (b(0) && b(4)) {
          FF(120); move(0, 0, 0);
          break;
        }
        else { LL(0); AddPATH('L'); }
      }
      // right side black (S1+S2 black, S4+S5 white): go straight if the line continues, else turn right
      else if (w(4) && w(3) && b(1) && b(0)) {
        FF(60);
        if (b(3) || b(2) || b(1)) { pidTime(35, 0.015, 0.25, 200); AddPATH('F'); }
        else { RR(0); AddPATH('R'); }
      }
    }
    else if (w(0) && w(1) && w(2) && w(3) && w(4)) { Uturn(); AddPATH('B'); }
    pid(35, 0.015, 0.25);
  }
  Cal_LSRB_ALGORITHM();
  return;
}

void RunMazePATH() {
  int pathIdx = 0;
  while (true) {
    if ((b(0) && b(1)) || (b(3) && b(4))) {
      if (pathIdx >= shortPathLength) { move(0, 0, 0); return; }

      char dir = shortPATH[pathIdx];
      pathIdx++;

      if (dir == 'L') LL(60);
      else if (dir == 'R') RR(60);
      else if (dir == 'F') FF(60);
      else if (dir == 'B') Uturn();
    }
    pid(35, 0.015, 0.25);
  }
}

void FF(long time) {
  move(35, 35, time);
}

// Turn LEFT until the LEFT sensor (index 4, S5) sees the line again
void LL(long time) {
  FF(time);
  move(-40, 30, 50);
  Read(F);
  while (F[4] < 100) {
    move(-40, 30, 0); Read(F);
  }
  pidTime(35, 0.015, 0.25, 200);
}

// Turn RIGHT until the RIGHT sensor (index 0, S1) sees the line again
void RR(long time) {
  FF(time);
  move(30, -40, 50);
  Read(F);
  while (F[0] < 100) {
    move(30, -40, 0); Read(F);
  }
  pidTime(35, 0.015, 0.25, 200);
}

// U-turn turns left, so it waits for the LEFT sensor (index 4)
void Uturn() {
  move(-40, 30, 50);
  Read(F);
  while (F[4] < 100) {
    move(-40, 30, 0); Read(F);
  }
  pidTime(35, 0.015, 0.25, 200);
}

void motor(int powL, int powR) {
  powL = constrain(powL, -100, 100);
  powR = constrain(powR, -100, 100);

  powL = (powL * 255) / 100;
  powR = (powR * 255) / 100;

  if (powL > 0) {
    digitalWrite(IN1, HIGH);
    digitalWrite(IN2, LOW);
    analogWrite(ENA, powL);
  } else if (powL == 0) {
    digitalWrite(IN1, HIGH);
    digitalWrite(IN2, HIGH);
    analogWrite(ENA, 255);
  } else {
    digitalWrite(IN1, LOW);
    digitalWrite(IN2, HIGH);
    analogWrite(ENA, -powL);
  }

  if (powR > 0) {
    digitalWrite(IN3, HIGH);
    digitalWrite(IN4, LOW);
    analogWrite(ENB, powR);
  } else if (powR == 0) {
    digitalWrite(IN3, HIGH);
    digitalWrite(IN4, HIGH);
    analogWrite(ENB, 0);
  } else {
    digitalWrite(IN3, LOW);
    digitalWrite(IN4, HIGH);
    analogWrite(ENB, -powR);
  }
}

void move(int powL, int powR, long time) {
  motor(powL, powR); delay(time);
}

void readPrivate(long *sensor_values) {
  unsigned char i, j;
  for (i = 0; i < numSensors; i++) sensor_values[i] = 0;
  for (j = 0; j < numSamplesPerSensor; j++) {
    for (i = 0; i < numSensors; i++) {
      sensor_values[i] += analogRead(pins[i]);
    }
  }
  for (i = 0; i < numSensors; i++) {
    sensor_values[i] = (sensor_values[i] + (numSamplesPerSensor >> 1)) / numSamplesPerSensor;
  }
}


void Read(long *sensorValue) {
  unsigned char i, j;
  readPrivate(sensorValue);
  for (i = 0; i < numSensors; i++) {
    sensorValue[i] = map(sensorValue[i], Min[i], Max[i], 1000, 0);
    if (sensorValue[i] > 1000) sensorValue[i] = 1000;
    else if (sensorValue[i] < 0) sensorValue[i] = 0;
  }
}

int ReadLine(long *sensorValue) {
  int on_line = 0;
  unsigned long avg = 0;
  unsigned int sum = 0;
  unsigned long value = 0;
  on_line = 0;
  Read(sensorValue);
  avg = 0;
  sum = 0;
  for (int i = 0; i < numSensors; i++) {
    value = sensorValue[i];
    if (Background == 1) {
      value = 1000 - value;
      sensorValue[i] = value;
    }
    if (value > 200) on_line = 1;
    if (value > 10) {
      avg += value * (i * 1000);
      sum += value;
    }
  }
  if (on_line == 0) {
    if (last_value < ((numSensors - 1) * 1000) / 2) return 0;
    else return (numSensors - 1) * 1000;
  }
  else last_value = avg / sum;
  return last_value;
}

void pid(int BaseSpeed, float Kp, float Kd) {
  Position = ReadLine(F);
  // Position 0 = right, 4000 = left, so the error is flipped compared with the old sketch.
  // A line on the left gives a negative error, which slows the left wheel and steers left.
  Error = 2000 - Position;
  PowerMotor = (Kp * Error) + (Kd * (Error - Last_Error));
  Last_Error = Error;
  LeftMotor = BaseSpeed + PowerMotor;
  RightMotor = BaseSpeed - PowerMotor;

  if (LeftMotor > BaseSpeed + (BaseSpeed * 0.88)) LeftMotor = BaseSpeed + (BaseSpeed * 0.88);
  if (LeftMotor <= 0) LeftMotor = -15;
  if (RightMotor > BaseSpeed + (BaseSpeed * 0.88)) RightMotor = BaseSpeed + (BaseSpeed * 0.88);
  if (RightMotor <= 0) RightMotor = -15;

  move(LeftMotor, RightMotor, 0);
}

void pidTime(int BaseSpeed, float Kp, float Kd, long Time) {
  unsigned long Start = millis();
  while (millis() - Start < Time) pid(BaseSpeed, Kp, Kd);
  move(0, 0, 0);
}

void viewSerial() {
  while (true) {
    readPrivate(F);
    for (int i = 0; i < numSensors; i++) {
      Serial.print(F[i]); Serial.print(",\t");
    }
    Serial.println();
  }
}

void viewReadLineSerial() {
  while (true) {
    for (int i = 0; i < numSensors; i++) {
      Serial.print(F[i]); Serial.print("\t");
    }
    Serial.println(ReadLine(F));
  }
}
