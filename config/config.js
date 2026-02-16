import dotenv from 'dotenv';
import { fileURLToPath } from 'url';
import { dirname, join } from 'path';

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);

dotenv.config({ path: join(__dirname, '..', '.env') });

export const config = {
  port: process.env.PORT || 3000,
  nodeEnv: process.env.NODE_ENV || 'development',
  
  // API Keys
  gemini: {
    apiKey: process.env.GEMINI_API_KEY || '',
  },
  
  gamma: {
    apiKey: process.env.GAMMA_API_KEY || '',
  },
  
  elevenlabs: {
    apiKey: process.env.ELEVENLABS_API_KEY || '',
    apiUrl: 'https://api.elevenlabs.io/v1',
  },
  
  // Paths
  paths: {
    uploads: join(__dirname, '..', 'uploads'),
    output: join(__dirname, '..', 'output'),
    temp: join(__dirname, '..', 'temp'),
    logs: join(__dirname, '..', 'logs'),
  },
  
  // Generation settings
  generation: {
    maxModules: 2,
    quizQuestions: 10,
    audioWpm: 150, // Default 140-160 WPM
    timeout: 300000, // 5 minutes in milliseconds
  },
  
  // Logging
  logging: {
    level: process.env.LOG_LEVEL || 'info',
  },
};

// Validate required API keys
const requiredKeys = ['GEMINI_API_KEY', 'ELEVENLABS_API_KEY'];
const missingKeys = requiredKeys.filter(key => !process.env[key]);

if (missingKeys.length > 0 && config.nodeEnv === 'production') {
  console.warn(`Warning: Missing API keys: ${missingKeys.join(', ')}`);
}

export default config;

