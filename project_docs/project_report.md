# TRUTHLENS AI
## Pause. Check. Share Kindly.

**SparkX Techfest 2026–27 – Junior Category, Generative AI**  
**Theme J2: KindSpace – Digital Safety & Emotional Wellbeing**

**School:** [Enter school name]  
**Team name:** [Enter team name]  
**Team members:** [Enter up to four names]  
**Mentor:** [Enter mentor name]  
**Project platform:** Python and Streamlit

---

## 1. Abstract

TruthLens AI is a student-focused digital safety application designed to encourage responsible online communication. Students frequently receive forwarded messages, unverified claims and hurtful comments through digital platforms. They may share information without checking its source or respond to unpleasant messages in an angry manner.

TruthLens provides four learning tools: a Claim Checker, Kind Reply Studio, Message Safety Scanner and Digital Wisdom Quiz.

The Claim Checker searches published fact-check reviews using Google's Fact Check Tools API. Gemini Generative AI explains retrieved evidence in simple language while following instructions not to invent sources or ratings. The Kind Reply Studio transforms hurtful messages into more respectful alternatives. The Message Safety Scanner uses a small set of Python keyword rules to flag selected phrases and display safety guidance. The quiz teaches students to pause, check, think and share kindly.

The application is developed using Python and Streamlit. Privacy safeguards include basic masking of common personal-data patterns, avoiding user accounts and not intentionally storing submitted messages.

TruthLens is an educational prototype. It does not make final truth judgments, diagnose emotional conditions or replace adult guidance.

## 2. Problem Statement

Students receive a large amount of information through digital communication. Some messages may be misleading, outdated or harmful. Students may also encounter online insults, bullying or distressing communication.

There is a need for a simple, student-friendly tool that encourages checking information, respectful communication and responsible digital behaviour.

## 3. Objectives

1. Help students search for published fact-check reviews.
2. Explain evidence in simple and understandable language.
3. Encourage kind and respectful online replies.
4. Demonstrate basic detection of selected harmful phrases.
5. Teach digital citizenship through an interactive quiz.
6. Demonstrate privacy and responsible AI safeguards.

## 4. Proposed Solution

TruthLens is a Python-based web application built using Streamlit. It combines API-based fact-check retrieval, Generative AI and local Python safety rules.

### Module 1 – Claim Checker

The student enters a claim. The application masks common personal-data patterns and searches published fact-check reviews. Retrieved review information is presented with the publisher, rating, date and source link. Gemini explains the evidence using only the retrieved records.

If no matching review is found, the application clearly states that no match was found. It does not treat the absence of a review as proof that a claim is true.

### Module 2 – Kind Reply Studio

The student enters a fictional hurtful message and selects a preferred tone. Gemini suggests a respectful alternative and explains why it is more constructive.

### Module 3 – Message Safety Scanner

Python checks the message against a small demonstration list of selected hurtful phrases and urgent safety phrases. It displays a warning or guidance when a listed phrase is detected.

This is a basic rule-based demonstration, not a complete cyberbullying detection model.

### Module 4 – Digital Wisdom Quiz

Students answer five questions about verifying information, protecting privacy and responding to harmful communication. The application displays their score and explanations.

## 5. Technology Used

- Python 3.10 or newer
- Streamlit
- Pandas
- Requests
- Google Fact Check Tools API
- Gemini API
- Visual Studio Code

## 6. System Architecture

1. Student enters a claim or sample message.
2. Streamlit receives the input.
3. Python validates and masks selected personal-data patterns.
4. The Claim Checker searches the Fact Check Tools API.
5. Gemini explains retrieved evidence or rewrites a message.
6. Local Python rules check selected message patterns.
7. Streamlit displays the result and educational guidance.

## 7. Responsible AI and Privacy

- The application is designed for fictional demonstration examples.
- Students are instructed not to enter names, private chats, addresses, passwords or personal identification details.
- Common email, phone-like and 12-digit patterns are masked before external processing.
- Pattern masking is imperfect and cannot guarantee complete anonymity.
- Submitted messages are not intentionally stored in a project database.
- API keys are stored outside the source code.
- The application does not make an unsupported true/false verdict.
- Publisher ratings are attributed to their original publishers.
- The application does not diagnose mental-health conditions.
- Urgent safety phrases trigger guidance to contact a trusted adult or local emergency help when necessary.
- AI-generated replies must be reviewed by a person before sharing.

## 8. Testing and Evaluation

The team will test the four modules using fictional examples and record the observed results in a testing sheet.

The evaluation will include:
- Application launch and stability
- Fact-check retrieval and no-match handling
- Evidence link availability
- AI explanation quality
- Respectful rewriting
- Safety keyword warnings
- Privacy masking
- Quiz scoring
- API failure handling

The team will report actual observations. It will not claim an accuracy percentage without a properly designed and sufficiently large evaluation.

## 9. Limitations

- Fact-check databases do not cover every claim.
- Similar wording may retrieve a review that does not exactly match the entered claim.
- The basic safety keyword list is incomplete.
- Personal-data masking may miss some identifying information.
- AI responses may contain mistakes.
- API services require internet connectivity and valid configuration.
- The application is primarily designed for English-language demonstrations.

## 10. Future Scope

- Add support for more Indian languages.
- Improve message safety classification using a properly evaluated model.
- Add supervised image-based misinformation education.
- Expand the digital citizenship quiz.
- Improve matching between the entered claim and retrieved reviews.
- Add a teacher-controlled demonstration and evaluation dashboard without retaining private student messages.

## 11. Conclusion

TruthLens AI demonstrates how Generative AI and Python can support safer digital communication. It encourages students to verify claims, communicate respectfully, protect privacy and seek help when necessary.

Its central message is simple:

**Pause. Check. Share Kindly.**

## 12. References

- SparkX Techfest 2026–27 rules and J2 challenge brief.
- Google Fact Check Tools API documentation.
- Google Gemini API documentation.
- Python documentation.
- Streamlit documentation.