// Edit as needed

const int KY018_PIN = 34;
const float ESP32_ADC_MAX = 4095.0;

float smooth_light() {
  float sum = 0;
  for (int i = 0; i < 50; i++) {
    sum += analogRead(KY018_PIN);
  }
  return sum / 50.0;
}

void setup() {
  Serial.begin(115200);
  delay(1000);

  Serial.println("KY-018 LDR Test Starting...");
}

void loop() {
    float lightVal = smooth_light();
    float adjustedLight = ESP32_ADC_MAX - lightVal;
    float percentageLight = (adjustedLight / ESP32_ADC_MAX) * 100.0;
    
    Serial.print("Light Intensity: "); Serial.print(percentageLight); Serial.println("%");
    Serial.print("Amount of Light: "); Serial.print(adjustedLight); Serial.println(" a.u.");
    delay(3000);
}