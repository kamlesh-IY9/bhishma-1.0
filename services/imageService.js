import axios from 'axios';
import config from '../config/config.js';
import logger, { logAPICall, logError } from '../utils/logger.js';

class ImageService {
  constructor() {
    this.apiKey = config.gamma?.apiKey;
    this.apiUrl = 'https://generativelanguage.googleapis.com'; // Use Gemini API instead of old Gamma API
  }

  /**
   * Generate image for module
   */
  async generateModuleImage(moduleTitle, moduleContent, courseContext) {
    const startTime = Date.now();
    logAPICall('Gamma', 'generateImage', 0, false);

    try {
      // Build prompt for image generation
      const prompt = this.buildImagePrompt(moduleTitle, moduleContent, courseContext);

      // Note: This is a placeholder - adjust based on actual Gamma API documentation
      // Gamma might use a different approach - this needs to be updated based on actual API
      const response = await axios.post(
        `${this.apiUrl}/images/generate`,
        {
          prompt: prompt,
          style: 'realistic',
          negative_prompt: 'text, letters, words, written content, captions, subtitles',
          width: 1920,
          height: 1080,
        },
        {
          headers: {
            'Authorization': `Bearer ${this.apiKey}`,
            'Content-Type': 'application/json',
          },
          timeout: 60000, // 60 second timeout
        }
      );

      const duration = Date.now() - startTime;
      logAPICall('Gamma', 'generateImage', duration, true);

      return {
        imageUrl: response.data.imageUrl || response.data.url,
        imageData: response.data,
      };
    } catch (error) {
      const duration = Date.now() - startTime;
      logAPICall('Gamma', 'generateImage', duration, false, error);
      logError(error, { service: 'Gamma', method: 'generateImage' });

      // Fallback: return placeholder or use alternative service
      logger.warn('Gamma image generation failed, using fallback');
      return this.generateFallbackImage(moduleTitle);
    }
  }

  /**
   * Build image generation prompt
   */
  buildImagePrompt(moduleTitle, moduleContent, courseContext) {
    // Extract key concepts from module content
    const concepts = this.extractKeyConcepts(moduleContent);
    
    return `A realistic, professional educational image representing: ${moduleTitle}. 
Key concepts: ${concepts.join(', ')}.
Style: Realistic, professional, educational, minimal or no text, clear visual representation.
Avoid: Text overlays, words, letters, captions, or written content in the image.
Focus: Visual metaphor or representation that helps learners understand the concept.`;
  }

  /**
   * Extract key concepts from module content
   */
  extractKeyConcepts(moduleContent) {
    // Simple extraction - can be enhanced with NLP
    if (typeof moduleContent === 'string') {
      // Extract keywords from content
      const words = moduleContent.toLowerCase().split(/\s+/);
      const commonWords = new Set(['the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by']);
      const keywords = words
        .filter(word => word.length > 5 && !commonWords.has(word))
        .slice(0, 5);
      return keywords;
    }
    
    // If moduleContent is structured
    if (moduleContent.sections) {
      const concepts = [];
      moduleContent.sections.forEach(section => {
        if (section.concepts) {
          section.concepts.forEach(concept => {
            concepts.push(concept.conceptTitle);
          });
        }
      });
      return concepts.slice(0, 5);
    }
    
    return [];
  }

  /**
   * Generate fallback image (placeholder or alternative method)
   */
  async generateFallbackImage(moduleTitle) {
    // This could use an alternative image generation service or return a placeholder
    logger.info('Using fallback image generation', { moduleTitle });
    
    // Return a placeholder URL or generate using alternative method
    return {
      imageUrl: `https://via.placeholder.com/1920x1080/025e9b/ffffff?text=${encodeURIComponent(moduleTitle)}`,
      isPlaceholder: true,
    };
  }

  /**
   * Download and save image
   */
  async downloadImage(imageUrl, savePath) {
    try {
      const response = await axios.get(imageUrl, {
        responseType: 'arraybuffer',
        timeout: 30000,
      });

      const fs = await import('fs-extra');
      await fs.writeFile(savePath, response.data);
      
      logger.info('Image downloaded successfully', { savePath });
      return savePath;
    } catch (error) {
      logError(error, { imageUrl, savePath });
      throw new Error(`Failed to download image: ${error.message}`);
    }
  }
}

export default new ImageService();

