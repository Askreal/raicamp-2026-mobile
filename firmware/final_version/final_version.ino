// =====================================================================
//  RAI CAMP 2026 - Line-maze robot - FINAL VERSION
//  Pin map: ENA D5, IN1 D2, IN2 D3, IN3 D4, IN4 D7, ENB D6
//  Sensors: A4 (index 0, left) ... A0 (index 4, right)
//  Source: the junior's sketch, marked final on 2026-12-15.
// =====================================================================

#define PWM1 5
#define INA1 2
#define INB1 3
#define PWM2 6
#define INA2 4
#define INB2 7

#define MAX_PATH 100
#define numSensors 5
#define numSamplesPerSensor 4
int pins[numSensors] = { A4, A3, A2, A1, A0 };
int Max[numSensors] = { 700, 700, 700, 700, 700 };
int Min[numSensors] = { 300, 300, 300, 300, 300 };
long F[numSensors];

int Background = 0, last_value = 0;
int Error, Last_Error, Integral, LeftMotor, RightMotor, PowerMotor, Position;

char path[MAX_PATH], shortPATH[MAX_PATH];
int pathLength = 0, shortPathLength = 0;

bool w(int pin) { if(analogRead(pins[pin]) > 500) return true; return false; }
bool b(int pin) { if(analogRead(pins[pin]) < 500) return true; return false; }

void initt() {
  Serial.begin(9600);
  pinMode(PWM1, OUTPUT);
  pinMode(INA1, OUTPUT);
  pinMode(INB1, OUTPUT);
  pinMode(PWM2, OUTPUT);
  pinMode(INA2, OUTPUT);
  pinMode(INB2, OUTPUT);
}

void setup() {
  initt();

  // viewSerial();
  // viewReadLineSerial();

  delay(3000);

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
      if (b(0) && b(1) && w(3) && w(4)) { LL(30); AddPATH('L'); }
      else if (b(0) && b(4)) {
        FF(60);
        if (b(0) && b(4)) {
          FF(120); move(0, 0, 0);
          break;
        }
        else { LL(0); AddPATH('L'); }
      }
      else if (w(0) && w(1) && b(3) && b(4)) {
        FF(60);
        if (b(1) || b(2) || b(3)) { pidTime(35, 0.015, 0.25, 200); AddPATH('F'); }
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

void LL(long time) {
  FF(time);
  move(-40, 30, 50);
  Read(F);
  while (F[0] < 100) {
    move(-40, 30, 0); Read(F);
  }
  pidTime(35, 0.015, 0.25, 200);
}

void RR(long time) {
  FF(time);
  move(30, -40, 50);
  Read(F);
  while (F[4] < 100) {
    move(30, -40, 0); Read(F);
  }
  pidTime(35, 0.015, 0.25, 200);
}

void Uturn() {
  move(-40, 30, 50);
  Read(F);
  while (F[0] < 100) {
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
    digitalWrite(INA1, HIGH);
    digitalWrite(INB1, LOW);
    analogWrite(PWM1, powL);
  } else if (powL == 0) {
    digitalWrite(INA1, HIGH);
    digitalWrite(INB1, HIGH);
    analogWrite(PWM1, 255);
  } else {
    digitalWrite(INA1, LOW);
    digitalWrite(INB1, HIGH);
    analogWrite(PWM1, -powL);
  }

  if (powR > 0) {
    digitalWrite(INA2, HIGH);
    digitalWrite(INB2, LOW);
    analogWrite(PWM2, powR);
  } else if (powR == 0) {
    digitalWrite(INA2, HIGH);
    digitalWrite(INB2, HIGH);
    analogWrite(PWM2, 0);
  } else {
    digitalWrite(INA2, LOW);
    digitalWrite(INB2, HIGH);
    analogWrite(PWM2, -powR);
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
    sensorValue[i] = map(sensorValue[i] , Min[i], Max[i] , 1000, 0);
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
  Error = Position - 2000;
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
