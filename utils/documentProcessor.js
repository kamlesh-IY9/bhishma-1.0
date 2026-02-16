import fs from 'fs-extra';
import path from 'path';
import mammoth from 'mammoth';
import pdfParse from 'pdf-parse';
import AdmZip from 'adm-zip';
import { fileURLToPath } from 'url';
import { dirname } from 'path';
import logger, { logActivity, logError } from './logger.js';

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);

/**
 * Process uploaded documents and extract text content
 */
export class DocumentProcessor {
  /**
   * Process a single document file
   */
  static async processDocument(filePath, mimeType) {
    logActivity('Document processing started', { filePath, mimeType });

    try {
      const ext = path.extname(filePath).toLowerCase();

      switch (ext) {
        case '.docx':
          return await this.processDOCX(filePath);
        case '.pdf':
          return await this.processPDF(filePath);
        case '.pptx':
          return await this.processPPTX(filePath);
        case '.zip':
          return await this.processZIP(filePath);
        default:
          throw new Error(`Unsupported file type: ${ext}`);
      }
    } catch (error) {
      logError(error, { filePath, mimeType });
      throw error;
    }
  }

  /**
   * Process DOCX file
   */
  static async processDOCX(filePath) {
    try {
      const buffer = await fs.readFile(filePath);
      const result = await mammoth.extractRawText({ buffer });
      return {
        content: result.value,
        metadata: {
          type: 'docx',
          messages: result.messages,
        },
      };
    } catch (error) {
      throw new Error(`Failed to process DOCX: ${error.message}`);
    }
  }

  /**
   * Process PDF file
   */
  static async processPDF(filePath) {
    try {
      const buffer = await fs.readFile(filePath);
      const data = await pdfParse(buffer);
      return {
        content: data.text,
        metadata: {
          type: 'pdf',
          pages: data.numpages,
          info: data.info,
        },
      };
    } catch (error) {
      throw new Error(`Failed to process PDF: ${error.message}`);
    }
  }

  /**
   * Process PPTX file
   */
  static async processPPTX(filePath) {
    try {
      const zip = new AdmZip(filePath);
      const zipEntries = zip.getEntries();

      let content = '';
      const slides = [];

      for (const entry of zipEntries) {
        if (entry.entryName.includes('slide') && entry.entryName.endsWith('.xml')) {
          const xmlContent = zip.readAsText(entry);
          // Extract text from XML (simplified - may need more sophisticated parsing)
          const textMatch = xmlContent.match(/<a:t[^>]*>([^<]+)<\/a:t>/g);
          if (textMatch) {
            const slideText = textMatch
              .map(match => match.replace(/<[^>]+>/g, ''))
              .join('\n');
            slides.push(slideText);
            content += slideText + '\n\n';
          }
        }
      }

      return {
        content: content.trim(),
        metadata: {
          type: 'pptx',
          slides: slides.length,
        },
      };
    } catch (error) {
      throw new Error(`Failed to process PPTX: ${error.message}`);
    }
  }

  /**
   * Process ZIP file containing multiple documents
   */
  static async processZIP(filePath) {
    try {
      const zip = new AdmZip(filePath);
      const zipEntries = zip.getEntries();
      const tempDir = path.join(__dirname, '..', 'temp', Date.now().toString());

      await fs.ensureDir(tempDir);

      const extractedFiles = [];
      const processedContent = [];

      // Extract all files
      for (const entry of zipEntries) {
        if (!entry.isDirectory) {
          const ext = path.extname(entry.entryName).toLowerCase();
          if (['.docx', '.pdf', '.pptx'].includes(ext)) {
            const extractPath = path.join(tempDir, entry.entryName);
            await fs.ensureDir(path.dirname(extractPath));
            await fs.writeFile(extractPath, entry.getData());
            extractedFiles.push(extractPath);
          }
        }
      }

      // Process each extracted file
      for (const file of extractedFiles) {
        try {
          const mimeType = this.getMimeType(file);
          const result = await this.processDocument(file, mimeType);
          processedContent.push({
            fileName: path.basename(file),
            ...result,
          });
        } catch (error) {
          logger.warn(`Failed to process file ${file}: ${error.message}`);
        }
      }

      // Cleanup temp directory
      await fs.remove(tempDir);

      return {
        content: processedContent.map(p => p.content).join('\n\n---\n\n'),
        metadata: {
          type: 'zip',
          filesProcessed: processedContent.length,
          files: processedContent.map(p => ({
            name: p.fileName,
            metadata: p.metadata,
          })),
        },
        processedFiles: processedContent,
      };
    } catch (error) {
      throw new Error(`Failed to process ZIP: ${error.message}`);
    }
  }

  /**
   * Get MIME type from file extension
   */
  static getMimeType(filePath) {
    const ext = path.extname(filePath).toLowerCase();
    const mimeTypes = {
      '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
      '.pdf': 'application/pdf',
      '.pptx': 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
      '.zip': 'application/zip',
    };
    return mimeTypes[ext] || 'application/octet-stream';
  }

  /**
   * Extract and analyze document content for course generation
   */
  static async analyzeDocument(content) {
    // This can be enhanced with AI analysis if needed
    return {
      wordCount: content.split(/\s+/).length,
      estimatedTime: Math.ceil(content.split(/\s+/).length / 150), // Rough estimate
      topics: this.extractTopics(content),
    };
  }

  /**
   * Extract potential topics from content (basic implementation)
   */
  static extractTopics(content) {
    // This is a simplified version - can be enhanced with NLP
    const sentences = content.split(/[.!?]+/).filter(s => s.trim().length > 20);
    return sentences.slice(0, 10).map(s => s.trim().substring(0, 100));
  }
}

export default DocumentProcessor;

