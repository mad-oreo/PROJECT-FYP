import type { FieldHelp } from "@/FieldLabel";

export const setupHelp = {
  age: { body: "Enter your age in whole years." },
  weight_kg: { body: "Use your current weight in kilograms. Decimals are fine.", example: "For 65.5 kilograms, enter 65.5." },
  height_cm: { body: "Enter your height in centimetres. PACU uses this and your weight to calculate BMI.", example: "If you’re 1.70 m tall, enter 170." },
  sex: { body: "Choose the option that matches your runner profile." },
  weekly_km: { body: "Add up all the kilometres you run in a typical week, including your longest run.", example: "5 km + 5 km + 8 km = 18 km per week." },
  runs_per_week: { body: "Count each run in that same week, including your long run.", example: "Two short runs and one long run = 3 runs." },
  long_run_km: { body: "Enter the distance of your longest single recent run.", example: "If you ran 5 km, 5 km and 8 km, enter 8 km." },
  experience_months: { body: "Count how many months you’ve been running regularly.", example: "1 year and 6 months = 18 months." },
  resting_hr: { body: "Check the resting heart rate in your watch or fitness app. Enter the number of beats per minute while at rest." },
  course: { body: "Choose the terrain of the race you plan to run.", example: "For a route with flat stretches and hills, select Mixed." },
  injury: { body: "Choose the option that best describes your past running injuries. You’ll report current pain separately during plan setup." },
  distance: { body: "Choose a distance you’ve raced and enter your best time for it. If you’ve never raced, select None." },
  finish: { body: "Enter your total time for the selected distance in hours, minutes and seconds.", example: "57 minutes and 31 seconds = 0:57:31." },
  target: { body: "Pick the distance you want to train for. It can differ from your personal best distance." },
  start: { body: "Choose the date you want to begin training." },
  race: { body: "Choose the date of the race. It must come after the plan start date." },
  pace: { body: "Enter the time it takes you to run one kilometre at a comfortable, conversational pace.", example: "An easy 5 km in 37:30 works out to 7:30 per kilometre." },
  max: { body: "Use your highest known heart rate during exercise. This field is optional. Leave it blank if you’re unsure." },
  day: { body: "Pick the day you normally have the most time to run.", example: "If the race is on a Sunday, Same weekday as the race gives you Sunday long runs." },
  pain: { body: "Turn this on if you’re injured or in pain today, even if you selected No injury for your history." },
  sleep: { body: "Think about your sleep over the past seven days. Rate it from 1 (very poor) to 5 (very good)." },
  muscles: { body: "Rate how recovered your muscles feel after your recent runs. Choose 1 for very poor recovery or 5 for very good recovery." },
  energy: { body: "Choose 1 if your energy has been very low, 3 for average or 5 for very high." },
  current: { body: "Check your current weekly distance and update it if your running routine has changed since the prediction." },
  replace: { body: "Only confirm if you want to replace the current plan. Read the warning above before continuing." },
} satisfies Record<string, FieldHelp>;

export const recoveryHelp = [setupHelp.sleep, setupHelp.muscles, setupHelp.energy];
