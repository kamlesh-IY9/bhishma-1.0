import winston from 'winston';
import { join } from 'path';
import { existsSync, mkdirSync } from 'fs-extra';
import config from '../config/config.js';

// Ensure logs directory exists
const logsDir = config.paths.logs;
if (!existsSync(logsDir)) {
  mkdirSync(logsDir, { recursive: true });
}

// Create logger instance
const logger = winston.createLogger({
  level: config.logging.level,
  format: winston.format.combine(
    winston.format.timestamp({ format: 'YYYY-MM-DD HH:mm:ss' }),
    winston.format.errors({ stack: true }),
    winston.format.splat(),
    winston.format.json()
  ),
  defaultMeta: { service: 'course-generation' },
  transports: [
    // Write all logs to console
    new winston.transports.Console({
      format: winston.format.combine(
        winston.format.colorize(),
        winston.format.printf(({ timestamp, level, message, ...meta }) => {
          let msg = `${timestamp} [${level}]: ${message}`;
          if (Object.keys(meta).length > 0) {
            msg += ` ${JSON.stringify(meta)}`;
          }
          return msg;
        })
      ),
    }),
    // Write all logs to file
    new winston.transports.File({
      filename: join(logsDir, 'error.log'),
      level: 'error',
    }),
    new winston.transports.File({
      filename: join(logsDir, 'combined.log'),
    }),
  ],
});

// Helper functions for structured logging
export const logActivity = (activity, data = {}) => {
  logger.info(`Activity: ${activity}`, data);
};

export const logError = (error, context = {}) => {
  logger.error(`Error: ${error.message}`, {
    error: error.stack,
    ...context,
  });
};

export const logGenerationStart = (userId, type) => {
  logger.info('Course generation started', { userId, type, timestamp: new Date().toISOString() });
};

export const logGenerationProgress = (userId, step, progress) => {
  logger.info('Generation progress', { userId, step, progress, timestamp: new Date().toISOString() });
};

export const logGenerationComplete = (userId, duration, success = true) => {
  logger.info('Course generation completed', {
    userId,
    duration,
    success,
    timestamp: new Date().toISOString(),
  });
};

export const logAPICall = (service, endpoint, duration, success = true, error = null) => {
  logger.info('API call', {
    service,
    endpoint,
    duration,
    success,
    error: error?.message || null,
    timestamp: new Date().toISOString(),
  });
};

export default logger;

