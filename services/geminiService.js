import { GoogleGenerativeAI } from '@google/generative-ai';
import config from '../config/config.js';
import logger, { logAPICall, logError } from '../utils/logger.js';

class GeminiService {
  constructor() {
    if (!config.gemini.apiKey) {
      throw new Error('Gemini API key is not configured');
    }
    this.genAI = new GoogleGenerativeAI(config.gemini.apiKey);
    this.model = this.genAI.getGenerativeModel({ model: 'gemini-2.5-pro' });
  }

  /**
   * Generate course outline
   */
  async generateCourseOutline(userInput) {
    const startTime = Date.now();
    logAPICall('Gemini', 'generateCourseOutline', 0, false);

    try {
      const prompt = this.buildOutlinePrompt(userInput);
      const result = await this.model.generateContent(prompt);
      const response = await result.response;
      const text = response.text();

      const duration = Date.now() - startTime;
      logAPICall('Gemini', 'generateCourseOutline', duration, true);

      return this.parseOutlineResponse(text);
    } catch (error) {
      const duration = Date.now() - startTime;
      logAPICall('Gemini', 'generateCourseOutline', duration, false, error);
      logError(error, { service: 'Gemini', method: 'generateCourseOutline' });
      throw error;
    }
  }

  /**
   * Generate module content
   */
  async generateModuleContent(moduleNumber, moduleTitle, courseContext, userInput) {
    const startTime = Date.now();
    logAPICall('Gemini', 'generateModuleContent', 0, false);

    try {
      const prompt = this.buildModuleContentPrompt(moduleNumber, moduleTitle, courseContext, userInput);
      const result = await this.model.generateContent(prompt);
      const response = await result.response;
      const text = response.text();

      const duration = Date.now() - startTime;
      logAPICall('Gemini', 'generateModuleContent', duration, true);

      return this.parseModuleContentResponse(text);
    } catch (error) {
      const duration = Date.now() - startTime;
      logAPICall('Gemini', 'generateModuleContent', duration, false, error);
      logError(error, { service: 'Gemini', method: 'generateModuleContent' });
      throw error;
    }
  }

  /**
   * Generate knowledge check questions
   */
  async generateKnowledgeCheck(moduleContent, moduleTitle) {
    const startTime = Date.now();
    logAPICall('Gemini', 'generateKnowledgeCheck', 0, false);

    try {
      const prompt = this.buildKnowledgeCheckPrompt(moduleContent, moduleTitle);
      const result = await this.model.generateContent(prompt);
      const response = await result.response;
      const text = response.text();

      const duration = Date.now() - startTime;
      logAPICall('Gemini', 'generateKnowledgeCheck', duration, true);

      return this.parseKnowledgeCheckResponse(text);
    } catch (error) {
      const duration = Date.now() - startTime;
      logAPICall('Gemini', 'generateKnowledgeCheck', duration, false, error);
      logError(error, { service: 'Gemini', method: 'generateKnowledgeCheck' });
      throw error;
    }
  }

  /**
   * Generate final quiz
   */
  async generateQuiz(allModuleContent, courseTitle) {
    const startTime = Date.now();
    logAPICall('Gemini', 'generateQuiz', 0, false);

    try {
      const prompt = this.buildQuizPrompt(allModuleContent, courseTitle);
      const result = await this.model.generateContent(prompt);
      const response = await result.response;
      const text = response.text();

      const duration = Date.now() - startTime;
      logAPICall('Gemini', 'generateQuiz', duration, true);

      return this.parseQuizResponse(text);
    } catch (error) {
      const duration = Date.now() - startTime;
      logAPICall('Gemini', 'generateQuiz', duration, false, error);
      logError(error, { service: 'Gemini', method: 'generateQuiz' });
      throw error;
    }
  }

  /**
   * Build prompt for course outline generation
   */
  buildOutlinePrompt(userInput) {
    return `You are an expert instructional designer creating a course outline. Generate a comprehensive course outline with exactly 2 modules.

Context:
- Target Audience: ${userInput.targetAudience || 'General'}
- Institute/Organization: ${userInput.institute || 'Not specified'}
- Relevant Laws/Guidelines: ${userInput.relevantLaws || 'US Federal Guidelines'}
- Tone: ${userInput.tone || 'Professional'}
- Course Title: ${userInput.courseTitle || 'Course Title'}

Requirements:
1. Generate exactly 2 modules (no more, no less)
2. Each module should have a clear title and learning objectives
3. Content must be factually correct, contextually relevant, and compliant with US federal guidelines
4. No hallucinations or plagiarism
5. Structure should be professional and educational

Format your response as JSON with this structure:
{
  "courseTitle": "Course Title",
  "courseDescription": "Brief description",
  "modules": [
    {
      "moduleNumber": 1,
      "moduleTitle": "Module Title",
      "learningObjectives": ["objective1", "objective2", "objective3"],
      "estimatedTime": "X minutes"
    },
    {
      "moduleNumber": 2,
      "moduleTitle": "Module Title",
      "learningObjectives": ["objective1", "objective2", "objective3"],
      "estimatedTime": "X minutes"
    }
  ]
}`;
  }

  /**
   * Build prompt for module content generation
   */
  buildModuleContentPrompt(moduleNumber, moduleTitle, courseContext, userInput) {
    return `You are an expert instructional designer creating detailed module content. Generate comprehensive, engaging content for Module ${moduleNumber}.

Module Title: ${moduleTitle}
Course Context: ${courseContext.courseTitle}
Target Audience: ${userInput.targetAudience || 'General'}
Institute/Organization: ${userInput.institute || 'Not specified'}
Relevant Laws/Guidelines: ${userInput.relevantLaws || 'US Federal Guidelines'}
Tone: ${userInput.tone || 'Professional'}

Requirements:
1. Generate comprehensive, well-structured content
2. Include clear explanations of concepts
3. Add a real-life relatable scenario at the end of each major concept explanation (keep anonymous, no institution names)
4. For scenarios, include:
   - Scenario description
   - "What you should do?"
   - "Why does it matter?"
5. Content must be factually correct, contextually relevant, and compliant with US federal guidelines
6. No hallucinations or plagiarism
7. Use natural, flowing language
8. Break content into logical sections

Format your response as JSON:
{
  "moduleNumber": ${moduleNumber},
  "moduleTitle": "${moduleTitle}",
  "sections": [
    {
      "sectionTitle": "Section Title",
      "content": "Detailed content here...",
      "concepts": [
        {
          "conceptTitle": "Concept Name",
          "explanation": "Detailed explanation...",
          "scenario": {
            "description": "Anonymous real-life scenario...",
            "whatToDo": "What you should do...",
            "whyItMatters": "Why this matters..."
          }
        }
      ]
    }
  ],
  "summary": "Module summary"
}`;
  }

  /**
   * Build prompt for knowledge check generation
   */
  buildKnowledgeCheckPrompt(moduleContent, moduleTitle) {
    return `Generate a knowledge check question for this module content. Create ONE high-quality multiple-choice question with ONE correct answer.

Module Title: ${moduleTitle}
Module Content: ${JSON.stringify(moduleContent, null, 2)}

Requirements:
1. Question must be contextually relevant to the module content
2. Must have exactly 4 options (A, B, C, D)
3. Only ONE correct answer
4. Provide detailed feedback for correct and incorrect answers explaining WHY
5. Question should test understanding, not just recall
6. No plagiarism or repeated questions

Format your response as JSON:
{
  "question": "Question text?",
  "options": {
    "A": "Option A",
    "B": "Option B",
    "C": "Option C",
    "D": "Option D"
  },
  "correctAnswer": "A",
  "feedback": {
    "correct": "Detailed explanation of why this is correct...",
    "incorrect": "Detailed explanation of what was wrong and why the correct answer is better..."
  }
}`;
  }

  /**
   * Build prompt for quiz generation
   */
  buildQuizPrompt(allModuleContent, courseTitle) {
    return `Generate a comprehensive quiz with exactly 10 questions covering all module content. Ensure questions are contextually relevant and not repeated from knowledge checks.

Course Title: ${courseTitle}
All Module Content: ${JSON.stringify(allModuleContent, null, 2)}

Requirements:
1. Exactly 10 questions (no more, no less)
2. Mix of question types (understanding, application, analysis)
3. Each question must have exactly 4 options (A, B, C, D)
4. Only ONE correct answer per question
5. Provide detailed feedback for correct and incorrect answers
6. Questions must be contextually relevant to the course content
7. NO repeated questions from knowledge checks
8. NO plagiarism
9. Cover content from all modules proportionally

Format your response as JSON:
{
  "quizTitle": "Course Quiz",
  "questions": [
    {
      "questionNumber": 1,
      "question": "Question text?",
      "options": {
        "A": "Option A",
        "B": "Option B",
        "C": "Option C",
        "D": "Option D"
      },
      "correctAnswer": "A",
      "feedback": {
        "correct": "Explanation...",
        "incorrect": "Explanation..."
      }
    }
  ]
}`;
  }

  /**
   * Parse outline response
   */
  parseOutlineResponse(text) {
    try {
      // Extract JSON from markdown code blocks if present
      const jsonMatch = text.match(/```json\s*([\s\S]*?)\s*```/) || text.match(/```\s*([\s\S]*?)\s*```/);
      const jsonText = jsonMatch ? jsonMatch[1] : text;
      return JSON.parse(jsonText.trim());
    } catch (error) {
      logger.error('Failed to parse outline response', { text, error });
      // Fallback: try to extract structured data manually
      return this.fallbackParseOutline(text);
    }
  }

  /**
   * Parse module content response
   */
  parseModuleContentResponse(text) {
    try {
      const jsonMatch = text.match(/```json\s*([\s\S]*?)\s*```/) || text.match(/```\s*([\s\S]*?)\s*```/);
      const jsonText = jsonMatch ? jsonMatch[1] : text;
      return JSON.parse(jsonText.trim());
    } catch (error) {
      logger.error('Failed to parse module content response', { error });
      throw new Error(`Failed to parse module content: ${error.message}`);
    }
  }

  /**
   * Parse knowledge check response
   */
  parseKnowledgeCheckResponse(text) {
    try {
      const jsonMatch = text.match(/```json\s*([\s\S]*?)\s*```/) || text.match(/```\s*([\s\S]*?)\s*```/);
      const jsonText = jsonMatch ? jsonMatch[1] : text;
      return JSON.parse(jsonText.trim());
    } catch (error) {
      logger.error('Failed to parse knowledge check response', { error });
      throw new Error(`Failed to parse knowledge check: ${error.message}`);
    }
  }

  /**
   * Parse quiz response
   */
  parseQuizResponse(text) {
    try {
      const jsonMatch = text.match(/```json\s*([\s\S]*?)\s*```/) || text.match(/```\s*([\s\S]*?)\s*```/);
      const jsonText = jsonMatch ? jsonMatch[1] : text;
      return JSON.parse(jsonText.trim());
    } catch (error) {
      logger.error('Failed to parse quiz response', { error });
      throw new Error(`Failed to parse quiz: ${error.message}`);
    }
  }

  /**
   * Fallback parsing for outline
   */
  fallbackParseOutline(text) {
    // Basic fallback - can be enhanced
    const modules = [];
    const moduleMatches = text.match(/Module\s+(\d+)[:\-]\s*(.+?)(?=Module|\n\n|$)/gis);
    
    if (moduleMatches) {
      moduleMatches.forEach((match, index) => {
        const number = index + 1;
        const titleMatch = match.match(/Module\s+\d+[:\-]\s*(.+?)(?:\n|$)/i);
        modules.push({
          moduleNumber: number,
          moduleTitle: titleMatch ? titleMatch[1].trim() : `Module ${number}`,
          learningObjectives: [],
          estimatedTime: "30 minutes",
        });
      });
    }

    return {
      courseTitle: "Generated Course",
      courseDescription: "A comprehensive course",
      modules: modules.length >= 2 ? modules.slice(0, 2) : [
        { moduleNumber: 1, moduleTitle: "Module 1", learningObjectives: [], estimatedTime: "30 minutes" },
        { moduleNumber: 2, moduleTitle: "Module 2", learningObjectives: [], estimatedTime: "30 minutes" },
      ],
    };
  }
}

export default new GeminiService();

