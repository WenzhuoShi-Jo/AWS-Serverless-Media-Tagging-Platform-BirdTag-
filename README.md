AWS Serverless Media Tagging Platform (BirdTag)

A serverless solution for automatic media file tagging, storage, search, and notifications using AWS Lambda, S3, DynamoDB, SNS, and API Gateway.

Features
AI-powered tagging for audio, images, and video (e.g., bird species detection)

Serverless, event-driven architecture

Metadata search and file management via REST API

Real-time user notifications (SNS)

Simple web demo (index.html)

Structure
 birdnet_audio_tagger/           # Audio tagging Lambda (BirdNET)
 lambda-image-video-detection/   # Image/video tagging Lambda
 lambda-thumbnail-image/         # Thumbnail generator Lambda
 lambda-uploadFile.py            # S3 upload API Lambda
 lambda-notification.py          # SNS notification Lambda
 lambda-subscribe.py             # Subscription handler Lambda
 lambda_query.py                 # Metadata query Lambda
 lambda_update.py                # Metadata update Lambda
 lambda_delete.py                # Delete Lambda
 index.html                      # Frontend (demo)
 README.md

Quick Start
Deploy Lambda functions to AWS.

Create/configure: S3 (storage), DynamoDB (metadata), SNS (notifications), API Gateway (REST API).

Test via index.html (demo UI) or API calls.