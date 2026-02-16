import fs from 'fs-extra';
import path from 'path';
import { fileURLToPath } from 'url';
import { dirname } from 'path';
import { Builder } from 'xml2js';
import logger, { logActivity } from '../utils/logger.js';

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);

class xAPIGenerator {
  /**
   * Generate xAPI package from course data
   */
  async generatePackage(courseData, outputPath) {
    logActivity('xAPI package generation started', { outputPath });

    try {
      // Create output directory structure
      await fs.ensureDir(outputPath);
      const assetsDir = path.join(outputPath, 'assets');
      await fs.ensureDir(assetsDir);

      // Generate all files
      await this.generateIndexHTML(courseData, outputPath);
      await this.generateTinCanXML(courseData, outputPath);
      await this.generateJSON(courseData, outputPath);
      await this.copyAssets(courseData, assetsDir);

      logActivity('xAPI package generation completed', { outputPath });
      return outputPath;
    } catch (error) {
      logger.error('Failed to generate xAPI package', { error, outputPath });
      throw error;
    }
  }

  /**
   * Generate index.html file
   */
  async generateIndexHTML(courseData, outputPath) {
    const htmlContent = this.buildHTMLContent(courseData);
    const htmlPath = path.join(outputPath, 'index.html');
    await fs.writeFile(htmlPath, htmlContent);
    logActivity('index.html generated', { htmlPath });
  }

  /**
   * Build HTML content for the course
   */
  buildHTMLContent(courseData) {
    const { course, modules, quiz } = courseData;

    return `<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>${course.title}</title>
    <link rel="stylesheet" href="assets/styles.css">
    <script src="https://cdn.jsdelivr.net/npm/xapiwrapper@latest/dist/xapiwrapper.min.js"></script>
</head>
<body>
    <div class="course-container">
        <!-- Course Header -->
        <header class="course-header">
            <h1 class="course-title">${this.escapeHtml(course.title)}</h1>
            <div class="progress-bar">
                <div class="progress-fill" id="progressFill" style="width: 0%"></div>
            </div>
        </header>

        <!-- Course Outline -->
        <section class="course-outline" id="courseOutline">
            <h2>Course Outline</h2>
            <p class="course-description">${this.escapeHtml(course.description)}</p>
            <ul class="outline-list">
                ${modules.map((module, index) => `
                    <li class="outline-item">
                        <span class="module-number">Module ${module.moduleNumber}</span>
                        <span class="module-title">${this.escapeHtml(module.moduleTitle)}</span>
                    </li>
                `).join('')}
            </ul>
            <button class="btn-primary" onclick="startCourse()">Start Course</button>
        </section>

        <!-- Modules -->
        ${modules.map((module, moduleIndex) => `
            <section class="module-section" id="module-${module.moduleNumber}" style="display: none;">
                <div class="module-header">
                    <h2 class="module-title">Module ${module.moduleNumber}: ${this.escapeHtml(module.moduleTitle)}</h2>
                    <div class="module-progress">Module ${module.moduleNumber} of ${modules.length}</div>
                </div>

                <div class="module-content">
                    ${this.buildModuleContent(module)}
                </div>

                ${module.imagePath ? `
                    <div class="module-image">
                        <img src="assets/${path.basename(module.imagePath)}" alt="${this.escapeHtml(module.moduleTitle)}" loading="lazy">
                    </div>
                ` : ''}

                ${module.audioPath ? `
                    <div class="module-audio">
                        <audio id="audio-${module.moduleNumber}" controls autoplay>
                            <source src="assets/${path.basename(module.audioPath)}" type="audio/mpeg">
                            Your browser does not support the audio element.
                        </audio>
                        <div class="audio-transcript">
                            <details>
                                <summary>View Transcript</summary>
                                <p>${this.escapeHtml(module.transcript || '')}</p>
                            </details>
                        </div>
                    </div>
                ` : ''}

                <!-- Knowledge Check -->
                ${module.knowledgeCheck ? `
                    <div class="knowledge-check" id="kc-${module.moduleNumber}">
                        <h3>Knowledge Check</h3>
                        ${this.buildKnowledgeCheckHTML(module.knowledgeCheck, module.moduleNumber)}
                    </div>
                ` : ''}

                <div class="module-navigation">
                    ${moduleIndex > 0 ? `<button class="btn-secondary" onclick="previousModule()">Previous Module</button>` : ''}
                    ${moduleIndex < modules.length - 1 ? `<button class="btn-primary" id="next-${module.moduleNumber}" onclick="nextModule()" disabled>Next Module</button>` : ''}
                </div>
            </section>
        `).join('')}

        <!-- Final Quiz -->
        <section class="quiz-section" id="quizSection" style="display: none;">
            <h2>Course Quiz</h2>
            <p>Please complete this quiz to finish the course. You must answer all questions correctly.</p>
            ${this.buildQuizHTML(quiz)}
            <button class="btn-primary" id="submitQuiz" onclick="submitQuiz()">Submit Quiz</button>
            <div id="quizResults" class="quiz-results" style="display: none;"></div>
        </section>

        <!-- Course Complete -->
        <section class="completion-section" id="completionSection" style="display: none;">
            <div class="completion-content">
                <h2>Congratulations!</h2>
                <p>You have successfully completed the course.</p>
                <button class="btn-primary" onclick="downloadCertificate()">Download Certificate</button>
            </div>
        </section>
    </div>

    <script src="assets/script.js"></script>
</body>
</html>`;
  }

  /**
   * Build module content HTML
   */
  buildModuleContent(module) {
    if (!module.content || !module.content.sections) {
      return '<p>No content available.</p>';
    }

    return module.content.sections.map(section => `
        <div class="content-section">
            <h3 class="section-title">${this.escapeHtml(section.sectionTitle)}</h3>
            <div class="section-content">
                ${this.formatContent(section.content)}
            </div>
            
            ${section.concepts ? section.concepts.map(concept => `
                <div class="concept-block">
                    <h4 class="concept-title">${this.escapeHtml(concept.conceptTitle)}</h4>
                    <p class="concept-explanation">${this.formatContent(concept.explanation)}</p>
                    
                    ${concept.scenario ? `
                        <div class="scenario-block">
                            <h5>Real-World Scenario</h5>
                            <p class="scenario-description">${this.formatContent(concept.scenario.description)}</p>
                            <div class="scenario-questions">
                                <p><strong>What you should do:</strong> ${this.formatContent(concept.scenario.whatToDo)}</p>
                                <p><strong>Why does it matter:</strong> ${this.formatContent(concept.scenario.whyItMatters)}</p>
                            </div>
                        </div>
                    ` : ''}
                </div>
            `).join('') : ''}
        </div>
    `).join('');
  }

  /**
   * Build knowledge check HTML
   */
  buildKnowledgeCheckHTML(knowledgeCheck, moduleNumber) {
    return `
        <div class="knowledge-check" id="kc-${moduleNumber}" style="display: none;">
            <h3>Knowledge Check</h3>
            <div class="question-block">
                <p class="question-text">${this.escapeHtml(knowledgeCheck.question)}</p>
                <div class="options">
                    ${Object.entries(knowledgeCheck.options).map(([key, value]) => `
                        <label class="option-label">
                            <input type="radio" name="kc-${moduleNumber}" value="${key}" onchange="checkKnowledgeCheck(${moduleNumber}, '${key}')" disabled>
                            <span>${key}. ${this.escapeHtml(value)}</span>
                        </label>
                    `).join('')}
                </div>
                <div id="kc-feedback-${moduleNumber}" class="feedback"></div>
            </div>
        </div>
        <div id="kc-lock-message-${moduleNumber}" class="lock-message" style="display: block;">
            <p>🔒 Please listen to the audio completely before attempting the knowledge check.</p>
        </div>
    `;
  }

  /**
   * Build quiz HTML
   */
  buildQuizHTML(quiz) {
    if (!quiz || !quiz.questions) {
      return '<p>No quiz questions available.</p>';
    }

    return `
        <div class="quiz-questions">
            ${quiz.questions.map((q, index) => `
                <div class="question-block" id="q-${index}">
                    <p class="question-number">Question ${index + 1}</p>
                    <p class="question-text">${this.escapeHtml(q.question)}</p>
                    <div class="options">
                        ${Object.entries(q.options).map(([key, value]) => `
                            <label class="option-label">
                                <input type="radio" name="quiz-q-${index}" value="${key}">
                                <span>${key}. ${this.escapeHtml(value)}</span>
                            </label>
                        `).join('')}
                    </div>
                    <div id="quiz-feedback-${index}" class="feedback"></div>
                </div>
            `).join('')}
        </div>
    `;
  }

  /**
   * Format content with paragraphs and formatting
   */
  formatContent(content) {
    if (!content) return '';
    
    // Convert markdown-like formatting to HTML
    let formatted = this.escapeHtml(content);
    
    // Convert double newlines to paragraphs
    formatted = formatted.split('\n\n').map(para => {
      para = para.trim();
      if (!para) return '';
      // Check if it's already a paragraph tag
      if (para.startsWith('<')) return para;
      return `<p>${para}</p>`;
    }).join('');

    // Convert single newlines to line breaks
    formatted = formatted.replace(/\n/g, '<br>');

    return formatted;
  }

  /**
   * Generate TinCan.xml file
   */
  async generateTinCanXML(courseData, outputPath) {
    const builder = new Builder({
      xmldec: { version: '1.0', encoding: 'UTF-8' },
    });

    const xmlObject = {
      tincan: {
        $: {
          xmlns: 'http://projecttincan.com/tincan.xsd',
        },
        activities: {
          activity: {
            $: {
              id: `http://coursegen.ai/courses/${courseData.course.id || 'course-1'}`,
              type: 'http://adlnet.gov/expapi/activities/course',
            },
            name: {
              'en-US': courseData.course.title,
            },
            description: {
              'en-US': courseData.course.description || '',
            },
            launch: 'index.html',
            'xapi:activity': {
              $: {
                'xmlns:xapi': 'http://www.tincanapi.co.uk/ns/xapi',
              },
              'xapi:launch': 'index.html',
            },
          },
        },
      },
    };

    const xml = builder.buildObject(xmlObject);
    const xmlPath = path.join(outputPath, 'tincan.xml');
    await fs.writeFile(xmlPath, xml);
    logActivity('tincan.xml generated', { xmlPath });
  }

  /**
   * Generate JSON manifest file
   */
  async generateJSON(courseData, outputPath) {
    const jsonPath = path.join(outputPath, 'course.json');
    await fs.writeJson(jsonPath, courseData, { spaces: 2 });
    logActivity('course.json generated', { jsonPath });
  }

  /**
   * Copy assets to assets folder
   */
  async copyAssets(courseData, assetsDir) {
    // Copy images
    if (courseData.modules) {
      for (const module of courseData.modules) {
        if (module.imagePath && await fs.pathExists(module.imagePath)) {
          const destPath = path.join(assetsDir, path.basename(module.imagePath));
          await fs.copy(module.imagePath, destPath);
        }
        
        if (module.audioPath && await fs.pathExists(module.audioPath)) {
          const destPath = path.join(assetsDir, path.basename(module.audioPath));
          await fs.copy(module.audioPath, destPath);
        }
      }
    }

    // Copy CSS and JS files
    await this.generateAssetsFiles(assetsDir);
  }

  /**
   * Generate CSS and JS asset files
   */
  async generateAssetsFiles(assetsDir) {
    // Generate CSS
    const cssContent = this.generateCSS();
    await fs.writeFile(path.join(assetsDir, 'styles.css'), cssContent);

    // Generate JS
    const jsContent = this.generateJS();
    await fs.writeFile(path.join(assetsDir, 'script.js'), jsContent);
  }

  /**
   * Generate CSS styles
   */
  generateCSS() {
    return `
/* Course Styles */
* {
    margin: 0;
    padding: 0;
    box-sizing: border-box;
}

body {
    font-family: 'Roboto', sans-serif;
    font-size: 17pt;
    line-height: 1.6;
    color: #333;
    background-color: #f5f5f5;
}

.course-container {
    max-width: 1200px;
    margin: 0 auto;
    background: white;
    min-height: 100vh;
    padding: 0;
}

/* Header */
.course-header {
    background: linear-gradient(135deg, #025e9b 0%, #4da1d9 100%);
    color: white;
    padding: 30px;
    text-align: center;
}

.course-title {
    font-size: 26pt;
    font-weight: 700;
    margin-bottom: 20px;
}

.progress-bar {
    width: 100%;
    height: 10px;
    background: rgba(255, 255, 255, 0.3);
    border-radius: 5px;
    overflow: hidden;
    margin-top: 20px;
}

.progress-fill {
    height: 100%;
    background: white;
    transition: width 0.3s ease;
}

/* Course Outline */
.course-outline {
    padding: 40px;
}

.course-outline h2 {
    font-size: 26pt;
    color: #025e9b;
    margin-bottom: 20px;
}

.course-description {
    font-size: 17pt;
    color: #4da1d9;
    margin-bottom: 30px;
    line-height: 1.8;
}

.outline-list {
    list-style: none;
    margin: 30px 0;
}

.outline-item {
    display: flex;
    align-items: center;
    padding: 15px;
    margin: 10px 0;
    background: #f9f9f9;
    border-left: 4px solid #025e9b;
    border-radius: 4px;
}

.module-number {
    font-weight: bold;
    color: #025e9b;
    margin-right: 15px;
    min-width: 100px;
}

/* Modules */
.module-section {
    padding: 40px;
}

.module-header {
    border-bottom: 2px solid #025e9b;
    padding-bottom: 20px;
    margin-bottom: 30px;
}

.module-title {
    font-size: 26pt;
    color: #025e9b;
    margin-bottom: 10px;
}

.module-progress {
    color: #4da1d9;
    font-size: 14pt;
}

.module-content {
    margin: 30px 0;
}

.content-section {
    margin: 30px 0;
    padding: 20px;
    background: #f9f9f9;
    border-radius: 8px;
}

.section-title {
    font-size: 22pt;
    color: #025e9b;
    margin-bottom: 15px;
}

.section-content {
    font-size: 17pt;
    color: #333;
    line-height: 1.8;
}

.concept-block {
    margin: 20px 0;
    padding: 20px;
    background: white;
    border-radius: 6px;
    border-left: 4px solid #4da1d9;
}

.concept-title {
    font-size: 20pt;
    color: #025e9b;
    margin-bottom: 10px;
}

.concept-explanation {
    font-size: 17pt;
    color: #333;
    line-height: 1.8;
}

/* Scenario Block */
.scenario-block {
    margin-top: 20px;
    padding: 20px;
    background: #e8f4f8;
    border-radius: 6px;
}

.scenario-block h5 {
    font-size: 18pt;
    color: #025e9b;
    margin-bottom: 10px;
}

.scenario-description {
    font-size: 17pt;
    color: #333;
    margin-bottom: 15px;
}

.scenario-questions {
    font-size: 17pt;
    color: #333;
}

.scenario-questions strong {
    color: #025e9b;
}

/* Images */
.module-image {
    margin: 30px 0;
    text-align: center;
}

.module-image img {
    max-width: 100%;
    height: auto;
    border-radius: 8px;
    box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
}

/* Audio */
.module-audio {
    margin: 30px 0;
    padding: 20px;
    background: #f9f9f9;
    border-radius: 8px;
}

.module-audio audio {
    width: 100%;
    margin-bottom: 10px;
}

.audio-transcript {
    margin-top: 15px;
}

.audio-transcript details {
    font-size: 14pt;
    color: #666;
}

/* Knowledge Check & Quiz */
.knowledge-check, .quiz-section {
    margin: 40px 0;
    padding: 30px;
    background: #f9f9f9;
    border-radius: 8px;
    border: 2px solid #025e9b;
}

.knowledge-check h3, .quiz-section h2 {
    font-size: 26pt;
    color: #025e9b;
    margin-bottom: 20px;
}

.question-block {
    margin: 20px 0;
    padding: 20px;
    background: white;
    border-radius: 6px;
}

.question-text {
    font-size: 17pt;
    color: #333;
    margin-bottom: 15px;
    font-weight: 500;
}

.options {
    margin: 15px 0;
}

.option-label {
    display: block;
    padding: 12px;
    margin: 8px 0;
    background: white;
    border: 2px solid #ddd;
    border-radius: 4px;
    cursor: pointer;
    transition: all 0.3s;
    font-size: 17pt;
}

.option-label:hover {
    border-color: #4da1d9;
    background: #f0f7fc;
}

.option-label input[type="radio"]:checked + span {
    color: #025e9b;
    font-weight: bold;
}

.option-label input[type="radio"]:checked ~ span {
    color: #025e9b;
}

.feedback {
    margin-top: 15px;
    padding: 15px;
    border-radius: 4px;
    font-size: 16pt;
}

.feedback.correct {
    background: #d4edda;
    color: #155724;
    border: 1px solid #c3e6cb;
}

.feedback.incorrect {
    background: #f8d7da;
    color: #721c24;
    border: 1px solid #f5c6cb;
}

/* Buttons */
.btn-primary, .btn-secondary {
    padding: 15px 30px;
    font-size: 17pt;
    border: none;
    border-radius: 6px;
    cursor: pointer;
    transition: all 0.3s;
    margin: 10px;
}

.btn-primary {
    background: #025e9b;
    color: white;
}

.btn-primary:hover:not(:disabled) {
    background: #034a7a;
}

.btn-primary:disabled {
    background: #ccc;
    cursor: not-allowed;
}

.btn-secondary {
    background: #4da1d9;
    color: white;
}

.btn-secondary:hover {
    background: #3a8bc4;
}

.module-navigation {
    display: flex;
    justify-content: space-between;
    margin: 40px 0;
    padding-top: 20px;
    border-top: 2px solid #ddd;
}

/* Completion Section */
.completion-section {
    padding: 60px 40px;
    text-align: center;
}

.completion-content h2 {
    font-size: 26pt;
    color: #025e9b;
    margin-bottom: 20px;
}

.completion-content p {
    font-size: 17pt;
    color: #333;
    margin-bottom: 30px;
}

/* Responsive */
@media (max-width: 768px) {
    .course-outline, .module-section {
        padding: 20px;
    }
    
    .course-title, .module-title {
        font-size: 22pt;
    }
    
    body {
        font-size: 15pt;
    }
}

/* First screen - no scroll requirement */
#courseOutline {
    min-height: calc(100vh - 200px);
    display: flex;
    flex-direction: column;
    justify-content: center;
}
`;
  }

  /**
   * Generate JavaScript for interactivity
   */
  generateJS() {
    return `
// Course state
let currentModule = 0;
let totalModules = 0;
let knowledgeChecksCompleted = {};
let quizAnswers = {};

// Initialize
document.addEventListener('DOMContentLoaded', function() {
    totalModules = document.querySelectorAll('.module-section').length;
    
    // Auto-play first audio when module loads
    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                const audio = entry.target.querySelector('audio[autoplay]');
                if (audio) {
                    audio.play().catch(e => console.log('Autoplay prevented:', e));
                }
            }
        });
    }, { threshold: 0.5 });
    
    document.querySelectorAll('.module-section').forEach(section => {
        observer.observe(section);
    });
});

function startCourse() {
    document.getElementById('courseOutline').style.display = 'none';
    currentModule = 1;
    showModule(currentModule);
    updateProgress();
}

function showModule(moduleNum) {
    document.querySelectorAll('.module-section').forEach(section => {
        section.style.display = 'none';
    });
    
    const moduleElement = document.getElementById('module-' + moduleNum);
    if (moduleElement) {
        moduleElement.style.display = 'block';
        moduleElement.scrollIntoView({ behavior: 'smooth', block: 'start' });

        // Ensure module tracking exists
        if (!moduleCompletionStatus) moduleCompletionStatus = {};
        if (!audioPlayed) audioPlayed = {};
        if (!moduleCompletionStatus[moduleNum]) {
            moduleCompletionStatus[moduleNum] = { audioFinished: false, contentViewed: false, knowledgeCheckPassed: false };
        }
        if (typeof audioPlayed[moduleNum] === 'undefined') audioPlayed[moduleNum] = false;

        // Hide KC until audio completes for this module
        const kcContainer = document.getElementById('kc-' + moduleNum);
        const kcLockMessage = document.getElementById('kc-lock-message-' + moduleNum);
        if (kcContainer) {
            if (!moduleCompletionStatus[moduleNum].audioFinished) {
                kcContainer.style.display = 'none';
                if (kcLockMessage) kcLockMessage.style.display = 'block';
                kcContainer.querySelectorAll('input[type="radio"]').forEach(r => r.disabled = true);
            } else {
                kcContainer.style.display = 'block';
                if (kcLockMessage) kcLockMessage.style.display = 'none';
                kcContainer.querySelectorAll('input[type="radio"]').forEach(r => r.disabled = false);
            }
        }

        // Auto-play audio if available
        const audio = moduleElement.querySelector('audio');
        if (audio && audio.hasAttribute('autoplay')) {
            setTimeout(() => {
                audio.play().catch(e => console.log('Autoplay prevented:', e));
            }, 500);
        }

        // If audio exists, listen for ended to unlock KC
        if (audio) {
            audio.currentTime = 0;
            audio.addEventListener('ended', function() {
                moduleCompletionStatus[moduleNum].audioFinished = true;
                if (kcContainer) {
                    kcContainer.style.display = 'block';
                    if (kcLockMessage) kcLockMessage.style.display = 'none';
                    kcContainer.querySelectorAll('input[type="radio"]').forEach(r => r.disabled = false);
                }
            }, { once: true });
        } else {
            // No audio, mark as finished and show KC
            moduleCompletionStatus[moduleNum].audioFinished = true;
            if (kcContainer) {
                kcContainer.style.display = 'block';
                if (kcLockMessage) kcLockMessage.style.display = 'none';
                kcContainer.querySelectorAll('input[type="radio"]').forEach(r => r.disabled = false);
            }
        }
    }
    updateProgress();
}

function nextModule() {
    if (currentModule < totalModules) {
        currentModule++;
        showModule(currentModule);
    } else {
        // Show quiz
        document.querySelectorAll('.module-section').forEach(section => {
            section.style.display = 'none';
        });
        document.getElementById('quizSection').style.display = 'block';
        updateProgress();
    }
}

function previousModule() {
    if (currentModule > 1) {
        currentModule--;
        showModule(currentModule);
    }
}

function checkKnowledgeCheck(moduleNum, selectedAnswer) {
    const knowledgeCheck = window.courseData?.modules?.[moduleNum - 1]?.knowledgeCheck;
    if (!knowledgeCheck) return;
    
    const feedbackDiv = document.getElementById('kc-feedback-' + moduleNum);
    const nextButton = document.getElementById('next-' + moduleNum);
    
    const isCorrect = selectedAnswer === knowledgeCheck.correctAnswer;
    
    if (isCorrect) {
        feedbackDiv.className = 'feedback correct';
        feedbackDiv.innerHTML = '<strong>Correct!</strong> ' + knowledgeCheck.feedback.correct;
        knowledgeChecksCompleted[moduleNum] = true;
        if (nextButton) nextButton.disabled = false;
        
        // Send xAPI statement
        sendXAPIStatement('answered', 'knowledge-check', moduleNum, true);
    } else {
        feedbackDiv.className = 'feedback incorrect';
        feedbackDiv.innerHTML = '<strong>Incorrect.</strong> ' + knowledgeCheck.feedback.incorrect + '<br/><button class="btn-secondary" onclick="tryKnowledgeCheckAgain(' + moduleNum + ')">Try Again</button>';
        if (nextButton) nextButton.disabled = false; // Allow infinite attempts but enable next
        
        // Send xAPI statement
        sendXAPIStatement('answered', 'knowledge-check', moduleNum, false);
    }
}

// Helper to retry knowledge-check selection
function tryKnowledgeCheckAgain(moduleNum) {
    const radios = document.querySelectorAll('input[name="kc-' + moduleNum + '"]');
    radios.forEach(r => r.checked = false);
    radios.forEach(r => r.disabled = false);
    const feedbackDiv = document.getElementById('kc-feedback-' + moduleNum);
    if (feedbackDiv) { feedbackDiv.className = 'feedback'; feedbackDiv.innerHTML = ''; }
}
}

function submitQuiz() {
    const quiz = window.courseData?.quiz;
    if (!quiz) return;
    
    let allCorrect = true;
    let totalQuestions = quizQuestions.length;
    let correctAnswers = 0;
    
    quizQuestions.forEach((question, index) => {
        const selected = document.querySelector('input[name="quiz-q-' + index + '"]:checked');
        const feedbackDiv = document.getElementById('quiz-feedback-' + index);
        
        if (!selected) {
            allCorrect = false;
            feedbackDiv.className = 'feedback incorrect';
            feedbackDiv.innerHTML = 'Please select an answer.';
            return;
        }
        

        quizAnswers[index] = selected.value;
        const isCorrect = selected.value === question.correctAnswer;
        
        if (isCorrect) {
            correctAnswers++;
            feedbackDiv.className = 'feedback correct';
            feedbackDiv.innerHTML = '<strong>Correct!</strong> ' + question.feedback.correct;
        } else {
            allCorrect = false;
            feedbackDiv.className = 'feedback incorrect';
            feedbackDiv.innerHTML = '<strong>Incorrect.</strong> ' + question.feedback.incorrect + '<br/><button class="btn-secondary" onclick="tryQuizQuestionAgain(' + index + ')">Try Again</button>';
        }
    });
    
    const resultsDiv = document.getElementById('quizResults');
    resultsDiv.style.display = 'block';
    resultsDiv.innerHTML = '<h3>Quiz Results</h3><p>You scored ' + correctAnswers + ' out of ' + totalQuestions + '.</p>';
    
    if (allCorrect) {
        resultsDiv.innerHTML += '<p class="success">Congratulations! You passed the quiz.</p>';
        document.getElementById('submitQuiz').style.display = 'none';
        
        // Show completion
        setTimeout(() => {
            document.getElementById('quizSection').style.display = 'none';
            document.getElementById('completionSection').style.display = 'block';
            updateProgress();
        }, 1000);
    }

// Allow user to retry a single quiz question after an incorrect answer
function tryQuizQuestionAgain(qIndex) {
    document.querySelectorAll('input[name="quiz-q-' + qIndex + '"]').forEach(r => r.checked = false);
    const feedbackDiv = document.getElementById('quiz-feedback-' + qIndex);
    if (feedbackDiv) { feedbackDiv.className = 'feedback'; feedbackDiv.innerHTML = ''; }
}
            
            // Send completion statement
            sendXAPIStatement('completed', 'course', null, true);
        }, 2000);
    } else {
        resultsDiv.innerHTML += '<p class="error">Please review your answers and try again. All answers must be correct to proceed.</p>';
    }
    
    sendXAPIStatement('completed', 'quiz', null, allCorrect);
}

function updateProgress() {
    let progress = 0;
    if (currentModule === 0) {
        progress = 0;
    } else if (currentModule <= totalModules) {
        progress = (currentModule / (totalModules + 1)) * 100; // +1 for quiz
    } else {
        progress = 100;
    }
    
    document.getElementById('progressFill').style.width = progress + '%';
}

function sendXAPIStatement(verb, objectType, moduleNum, result) {
    // xAPI statement implementation
    if (typeof ADL !== 'undefined' && ADL.XAPIWrapper) {
        // Parse LMS-specific parameters from URL
        var lmsSubscriptionId = getUrlParam('subscriptionId') || '';
        var lmsStudentID = getUrlParam('studentID') || '';
        var lmsPortalId = getUrlParam('portalId') || '';
        var lmsIdentifier = getUrlParam('identifier') || '';

        const statement = {
            actor: {
                mbox: 'mailto:learner@example.com',
                name: 'Learner'
            },
            verb: {
                id: 'http://adlnet.gov/expapi/verbs/' + verb,
                display: { 'en-US': verb }
            },
            object: {
                id: 'http://coursegen.ai/activities/' + objectType + (moduleNum ? '-' + moduleNum : ''),
                definition: {
                    name: { 'en-US': objectType + (moduleNum ? ' Module ' + moduleNum : '') }
                }
            },
            // LMS-specific fields (EmpowerLMS / Hygiena requirement)
            portalId: lmsPortalId || null,
            studentID: lmsStudentID || null,
            subscriptionId: lmsSubscriptionId || null,
            identifier: lmsIdentifier || null
        };
        
        if (result !== null) {
            statement.result = {
                success: result,
                completion: result
            };
        }
        
        // Send statement to LRS
        try {
            ADL.XAPIWrapper.sendStatement(statement, function(resp, obj) {
                console.log('xAPI statement sent:', verb, objectType, resp.status);
            });
        } catch(e) {
            console.error('Failed to send xAPI statement:', e);
        }
    }
}

function getUrlParam(name) {
    var match = RegExp('[?&]' + name + '=([^&]*)').exec(window.location.search);
    return match && decodeURIComponent(match[1].replace(/\+/g, ' '));
}

function downloadCertificate() {
    alert('Certificate download functionality to be implemented');
}

// Load course data from JSON if available
fetch('course.json')
    .then(response => response.json())
    .then(data => {
        window.courseData = data;
    })
    .catch(e => console.log('Could not load course.json:', e));
`;
  }

  /**
   * Escape HTML to prevent XSS
   */
  escapeHtml(text) {
    const map = {
      '&': '&amp;',
      '<': '&lt;',
      '>': '&gt;',
      '"': '&quot;',
      "'": '&#039;',
    };
    return String(text).replace(/[&<>"']/g, m => map[m]);
  }
}

export default new xAPIGenerator();

