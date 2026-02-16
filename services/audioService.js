import axios from 'axios';
import FormData from 'form-data';
import fs from 'fs-extra';
import config from '../config/config.js';
import logger, { logAPICall, logError } from '../utils/logger.js';

class AudioService {
  constructor() {
    this.apiKey = config.elevenlabs.apiKey;
    this.apiUrl = config.elevenlabs.apiUrl || 'https://api.elevenlabs.io/v1';
  }

  /**
   * Generate audio from text
   */
  async generateAudio(text, options = {}) {
    const startTime = Date.now();
    logAPICall('ElevenLabs', 'generateAudio', 0, false);

    try {
      const {
        voice = 'default', // Can be customized
        accent = 'american', // american, british, indian
        gender = 'neutral', // male, female
        speed = 1.0, // Speed multiplier (1.0 = normal)
      } = options;

      // Select voice based on accent and gender
      const voiceId = this.selectVoiceId(accent, gender);

      // Process text for natural pauses
      const processedText = this.processTextForAudio(text, speed);

      const response = await axios.post(
        `${this.apiUrl}/text-to-speech/${voiceId}`,
        {
          text: processedText,
          model_id: 'eleven_multilingual_v2',
          voice_settings: {
            stability: 0.5,
            similarity_boost: 0.75,
            style: 0.0,
            use_speaker_boost: true,
          },
          speed: speed,
        },
        {
          headers: {
            'Accept': 'audio/mpeg',
            'Content-Type': 'application/json',
            'xi-api-key': this.apiKey,
          },
          responseType: 'arraybuffer',
          timeout: 120000, // 2 minute timeout for audio generation
        }
      );

      const duration = Date.now() - startTime;
      logAPICall('ElevenLabs', 'generateAudio', duration, true);

      return {
        audioData: Buffer.from(response.data),
        mimeType: 'audio/mpeg',
        duration: this.estimateAudioDuration(text, speed),
      };
    } catch (error) {
      const duration = Date.now() - startTime;
      logAPICall('ElevenLabs', 'generateAudio', duration, false, error);
      logError(error, { service: 'ElevenLabs', method: 'generateAudio' });
      throw error;
    }
  }

  /**
   * Select voice ID based on accent and gender
   */
  selectVoiceId(accent, gender) {
    // Voice IDs for ElevenLabs - these need to be verified/updated based on actual available voices
    const voices = {
      american: {
        male: 'EXAVITQu4vr4xnSDxMaL', // Example ID - needs to be verified
        female: '21m00Tcm4TlvDq8ikWAM', // Example ID - needs to be verified
        neutral: 'EXAVITQu4vr4xnSDxMaL',
      },
      british: {
        male: 'ThT5KcBeYPX3keUQqHPh', // Example ID - needs to be verified
        female: 'EXAVITQu4vr4xnSDxMaL', // Example ID - needs to be verified
        neutral: 'ThT5KcBeYPX3keUQqHPh',
      },
      indian: {
        male: 'EXAVITQu4vr4xnSDxMaL', // Example ID - needs to be verified
        female: 'EXAVITQu4vr4xnSDxMaL', // Example ID - needs to be verified
        neutral: 'EXAVITQu4vr4xnSDxMaL',
      },
    };

    const accentKey = accent.toLowerCase() || 'american';
    const genderKey = gender.toLowerCase() || 'neutral';

    return voices[accentKey]?.[genderKey] || voices.american.neutral;
  }

  /**
   * Process text for natural audio pauses
   */
  processTextForAudio(text, speed) {
    // Target 140-160 WPM (words per minute)
    // Add natural pauses after sentences and important clauses
    let processed = text;

    // Add pauses after sentences
    processed = processed.replace(/\. /g, '. ... ');
    processed = processed.replace(/\? /g, '? ... ');
    processed = processed.replace(/! /g, '! ... ');

    // Add shorter pauses after commas in long sentences
    processed = processed.replace(/,(?=\s+[A-Z])/g, ', ...');

    // Remove excessive pauses
    processed = processed.replace(/\.\.\.\s+\.\.\./g, '...');

    return processed;
  }

  /**
   * Estimate audio duration based on text length and speed
   */
  estimateAudioDuration(text, speed) {
    const words = text.split(/\s+/).length;
    const wpm = 150 * speed; // Base 150 WPM, adjusted by speed
    const minutes = words / wpm;
    return Math.ceil(minutes * 60); // Return in seconds
  }

  /**
   * Generate audio for module content
   */
  async generateModuleAudio(moduleContent, options = {}) {
    try {
      // Extract all text content from module
      const text = this.extractTextFromModule(moduleContent);

      // Generate audio
      const audioResult = await this.generateAudio(text, options);

      return {
        ...audioResult,
        text: text,
        wordCount: text.split(/\s+/).length,
      };
    } catch (error) {
      logError(error, { method: 'generateModuleAudio' });
      throw error;
    }
  }

  /**
   * Extract readable text from module content
   */
  extractTextFromModule(moduleContent) {
    let text = '';

    if (typeof moduleContent === 'string') {
      return moduleContent;
    }

    if (moduleContent.moduleTitle) {
      text += `${moduleContent.moduleTitle}. `;
    }

    if (moduleContent.sections) {
      moduleContent.sections.forEach(section => {
        if (section.sectionTitle) {
          text += `${section.sectionTitle}. `;
        }
        
        if (section.content) {
          text += `${section.content} `;
        }

        if (section.concepts) {
          section.concepts.forEach(concept => {
            if (concept.conceptTitle) {
              text += `${concept.conceptTitle}. `;
            }
            if (concept.explanation) {
              text += `${concept.explanation} `;
            }
            if (concept.scenario) {
              text += `Real-world scenario. ${concept.scenario.description} `;
              if (concept.scenario.whatToDo) {
                text += `What you should do: ${concept.scenario.whatToDo} `;
              }
              if (concept.scenario.whyItMatters) {
                text += `Why this matters: ${concept.scenario.whyItMatters} `;
              }
            }
          });
        }
      });
    }

    if (moduleContent.summary) {
      text += `Summary: ${moduleContent.summary}`;
    }

    return text.trim();
  }

  /**
   * Save audio to file
   */
  async saveAudio(audioData, filePath) {
    try {
      await fs.writeFile(filePath, audioData);
      logger.info('Audio saved successfully', { filePath });
      return filePath;
    } catch (error) {
      logError(error, { filePath });
      throw new Error(`Failed to save audio: ${error.message}`);
    }
  }

  /**
   * Convert speed preference to numeric value
   */
  convertSpeedPreference(speedPreference) {
    // speedPreference could be "slow", "normal", "fast" or a number
    if (typeof speedPreference === 'number') {
      return Math.max(0.5, Math.min(2.0, speedPreference)); // Clamp between 0.5x and 2.0x
    }

    const speedMap = {
      slow: 0.8,
      normal: 1.0,
      fast: 1.2,
    };

    return speedMap[speedPreference?.toLowerCase()] || 1.0;
  }
}

export default new AudioService();

