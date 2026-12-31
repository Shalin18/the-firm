// What the film says and when. Read by the page that draws it and by node, which writes film.json and descriptions.vtt.
export const LENGTH = 25;
export const shots = [
  { start: 0, end: 5, tells: "Few salmon were left in 2018", texts: [{ text: "Illustration", from: 0.2, to: 4.8 }, { text: "In 2018 we counted 212 salmon", from: 0.2, to: 4.8 }], seen: "Under water, one salmon swims alone against the current, in green light. Words: Illustration. In 2018 we counted 212 salmon." },
  { start: 5, end: 8.8, tells: "Where they are counted", texts: [{ text: "The Kestrel, at the old mill", from: 5.2, to: 8.7 }], seen: "The river Kestrel in the evening, winding past hills to an old mill. Words: The Kestrel, at the old mill." },
  { start: 8.8, end: 14, tells: "More came in every year that was counted", texts: [{ text: "Salmon counted each year", from: 9, to: 13.8 }], seen: "A bar chart grows. Salmon counted each year: 212 in 2018, 305 in 2019, 468 in 2020, 731 in 2021, no count in 2022, 1240 in 2023, 1522 in 2024 and 1904 in 2025." },
  { start: 14, end: 17.5, tells: "Many came in 2025", texts: [{ text: "2025: 1904 salmon", from: 14.3, to: 17.3 }], seen: "Under water again, now full of salmon that all swim the same way. Words: 2025: 1904 salmon." },
  { start: 17.5, end: 20.5, tells: "The reason is not known", texts: [{ text: "Nobody knows why. Yet.", from: 17.7, to: 20.4 }], seen: "Close to the eye of one salmon, which passes slowly. Words: Nobody knows why. Yet." },
  { start: 20.5, end: 25, tells: "What the visitor can do", texts: [{ text: "Count with us. Ask at the desk.", from: 20.8, to: 24.95 }], seen: "Rings spread on dark water around the words: Count with us. Ask at the desk." },
];
export const chartAt = 12;
export const sources = [{ what: "Typeface: the sans-serif typeface of the computer", made_by: "Maker of the operating system", license: "Used through the system to draw a film, not handed on" }];
