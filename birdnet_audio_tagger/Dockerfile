#########################################################################
# 1. Use the Amazon Linux 2–based AWS Lambda Python 3.10 base image       #
#    Some regions cannot access public.ecr.aws, so we use the equivalent  #
#    Amazon-managed image hosted on Docker Hub:                           #
#    amazon/aws-lambda-python:3.10                                         #
#########################################################################
FROM amazon/aws-lambda-python:3.10

#########################################################################
# 2. Install system dependencies:                                         #
#    - unzip, curl, xz, tar: for unpacking and downloading a static ffmpeg #
#    - libsndfile: so that the soundfile library can handle audio I/O     #
#    - ca-certificates: ensure up-to-date SSL/TLS certificates, avoiding  #
#      pip install failures                                              #
#########################################################################
RUN yum -y update && \
    yum -y install unzip curl xz tar libsndfile ca-certificates && \
    update-ca-trust && \
    yum clean all

#########################################################################
# 3. Download and install a static build of ffmpeg into /usr/local/bin   #
#    We use the static build from John Van Sickle, which includes both    #
#    ffmpeg and ffprobe, so we can invoke them via subprocess in Lambda   #
#########################################################################
RUN mkdir -p /usr/local/bin && \
    curl -L https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-amd64-static.tar.xz \
      -o /tmp/ffmpeg-static.tar.xz && \
    tar -xJf /tmp/ffmpeg-static.tar.xz -C /tmp && \
    cp /tmp/ffmpeg-*-amd64-static/ffmpeg /usr/local/bin/ffmpeg && \
    cp /tmp/ffmpeg-*-amd64-static/ffprobe /usr/local/bin/ffprobe && \
    chmod +x /usr/local/bin/ffmpeg /usr/local/bin/ffprobe && \
    rm -rf /tmp/ffmpeg-* && \
    yum clean all

#########################################################################
# 4. Copy project files into the Lambda code directory (/var/task):      #
#    - lambda_function.py                                                #
#    - preprocess.py                                                     #
#    - requirements.txt                                                  #
#    - birdnet_analyzer/                                                 #
#########################################################################
COPY lambda_function.py /var/task/
COPY preprocess.py       /var/task/
COPY requirements.txt    /var/task/
COPY birdnet_analyzer    /var/task/birdnet_analyzer

#########################################################################
# 5. Install Python dependencies:                                        #
#    - numpy==1.23.5, scipy==1.9.3: manylinux wheels compatible with AL2 #
#    - soundfile, librosa: for audio processing                          #
#    - boto3: AWS SDK                                                    #
#    - tensorflow==2.9.1: provides the TFLite interpreter                #
#    Use --trusted-host to work around potential SSL/TLS issues          #
#########################################################################
RUN pip install --no-cache-dir \
        --trusted-host pypi.org \
        --trusted-host files.pythonhosted.org \
        -r /var/task/requirements.txt

#########################################################################
# 6. Patch birdnet_analyzer/model.py to replace tflite-runtime import    #
#    We no longer install tflite-runtime, so swap:                        #
#      import tflite_runtime.interpreter as tflite                       #
#    with                                                                 #
#      import tensorflow.lite as tflite                                   #
#    This makes tflite.Interpreter resolve to tensorflow.lite.Interpreter#
#########################################################################
RUN sed -i "s|import tflite_runtime.interpreter as tflite|import tensorflow.lite as tflite|" \
    /var/task/birdnet_analyzer/model.py

#########################################################################
# 7. Unzip the BirdNET-Analyzer model archive into /var/task/models/      #
#    Assumes the ZIP archive is present in the build context             #
#########################################################################
COPY BirdNET-Analyzer-model-V2.4.zip /tmp/BirdNET-Analyzer-model-V2.4.zip
RUN mkdir -p /var/task/models && \
    unzip /tmp/BirdNET-Analyzer-model-V2.4.zip -d /var/task/models/ && \
    rm /tmp/BirdNET-Analyzer-model-V2.4.zip

#########################################################################
# 8. Specify the Lambda function handler                                  #
#    Format: CMD ["<module>.<handler>"]                                  #
#    Here: lambda_function.lambda_handler                                #
#########################################################################
CMD ["lambda_function.lambda_handler"]