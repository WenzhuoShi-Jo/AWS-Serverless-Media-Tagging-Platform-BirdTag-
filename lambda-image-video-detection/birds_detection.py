#!/usr/bin/env python
# coding: utf-8

# requirements
# !pip install ultralytics supervision

from ultralytics import YOLO
import supervision as sv
import cv2 as cv
import os


# ... (image_prediction function remains the same) ...
def image_prediction(image_path, result_filename=None, save_dir = "./image_prediction_results", confidence=0.5, model="./model.pt"):
    """
    Function to display predictions of a pre-trained YOLO model on a given image.

    Parameters:
        image_path (str): Path to the image file. Can be a local path or a URL.
        result_path (str): If not None, this is the output filename.
        confidence (float): 0-1, only results over this value are saved.
        model (str): path to the model.
    """

    # Load YOLO model
    model = YOLO(model) # Renamed to model_obj to avoid conflict with parameter
    class_dict = model.names

    # Load image from local path
    img = cv.imread(image_path)

    # Check if image was loaded successfully
    if img is None:
        print("Couldn't load the image! Please check the image path.")
        return {} # Return empty dict on error

    # Get image dimensions
    h, w = img.shape[:2]

    # Calculate optimal thickness for boxes and text based on image resolution
    thickness = sv.calculate_optimal_line_thickness(resolution_wh=(w, h))
    text_scale = sv.calculate_optimal_text_scale(resolution_wh=(w, h))

    # Set up color palette for annotations
    color_palette = sv.ColorPalette.from_matplotlib('magma', 10)

    # Create box and label annotators
    box_annotator = sv.BoxAnnotator(thickness=thickness, color=color_palette)
    label_annotator = sv.LabelAnnotator(color=color_palette, text_scale=text_scale, 
                                        text_thickness=thickness, 
                                        text_position=sv.Position.TOP_LEFT)

    # Run the model on the image
    result = model(img)[0]

    # Convert YOLO result to Detections format
    detections = sv.Detections.from_ultralytics(result)
    
    species_counts = {}

    # Filter detections based on confidence threshold and check if any exist
    if detections.class_id is not None and len(detections.class_id) > 0:
        detections = detections[(detections.confidence > confidence)]

        if len(detections) > 0:
            # Create labels for the detected objects
            labels = [f"{class_dict[cls_id]} {conf*100:.2f}%" for cls_id, conf in 
                      zip(detections.class_id, detections.confidence)]

            # Annotate the image with boxes and labels
            box_annotator.annotate(img, detections=detections)
            label_annotator.annotate(img, detections=detections, labels=labels)

            # Count species for the image
            for cls_id in detections.class_id:
                species_name = class_dict[cls_id]
                species_counts[species_name] = species_counts.get(species_name, 0) + 1
        
    if result_filename:
        os.makedirs(save_dir, exist_ok=True)  # Ensure the save directory exists
        save_path = os.path.join(save_dir, result_filename)
        try:
            status = cv.imwrite(save_path, img)
            print(f"Image save status = {status}.")
        except Exception as e:
            print(f"Error saving image: {e}")
    else:
        print("Filename is none, result is not saved.")
    
    print(f"Detected species counts for {os.path.basename(image_path)}: {species_counts}")
    return species_counts


def video_prediction(video_path, result_filename=None, save_dir = "./video_prediction_results", confidence=0.5, model="./model.pt"):
    """
    Function to make predictions on video frames using a trained YOLO model and display the video with annotations.
    It also records the maximum count of each bird species observed in any single frame.

    Parameters:
        video_path (str): Path to the video file.
        result_filename (str, optional): The name of the output file where the annotated video will be saved. If None, video is not saved.
        save_dir (str): Directory to save the annotated video.
        confidence (float): Confidence threshold for detections (0-1).
        model (str): Path to the YOLO model file.
    Returns:
        dict: A dictionary containing the maximum count of each detected bird species across all frames.
              Example: {"crow": 3, "pigeon": 5}
    """
    max_species_counts_overall = {} # To store max count of each species across all frames
    cap = None # Initialize cap outside try block for finally clause
    out = None # Initialize out outside try block for finally clause

    try:
        # Load video info and extract width, height, and frames per second (fps)
        video_info = sv.VideoInfo.from_video_path(video_path=video_path)
        w, h, fps = int(video_info.width), int(video_info.height), int(video_info.fps)

        # Calculate the optimal thickness for annotations and text scale based on video resolution
        thickness = sv.calculate_optimal_line_thickness(resolution_wh=video_info.resolution_wh)
        text_scale = sv.calculate_optimal_text_scale(resolution_wh=video_info.resolution_wh)

        # Initialize YOLO model, tracker, and color lookup for annotations
        box_annotator = sv.BoxAnnotator(thickness=thickness, color_lookup=sv.ColorLookup.TRACK)
        label_annotator = sv.LabelAnnotator(text_scale=text_scale, text_thickness=thickness, 
                                            text_position=sv.Position.TOP_LEFT,
                                            color_lookup=sv.ColorLookup.TRACK)

        model = YOLO(model)  # Load your custom-trained YOLO model, Renamed to model_obj
        tracker = sv.ByteTrack(frame_rate=fps)  # Initialize the tracker with the video's frame rate
        class_dict = model.names  # Get the class labels from the model

        # Directory to save the video with annotations, if required
        if result_filename:
            os.makedirs(save_dir, exist_ok=True)  # Ensure save directory exists
            save_path = os.path.join(save_dir, result_filename)
            out = cv.VideoWriter(save_path, cv.VideoWriter_fourcc(*"XVID"), fps, (w, h))  # Initialize video writer
        
        # Capture the video from the given path
        cap = cv.VideoCapture(video_path)
        if not cap.isOpened():
            raise Exception("Error: couldn't open the video!")

        frame_number = 0
        # Process the video frame by frame
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:  # End of the video
                break
            
            frame_number += 1
            # Make predictions on the current frame using the YOLO model
            result = model(frame)[0]
            detections_from_model = sv.Detections.from_ultralytics(result)  # Convert model output to Detections format
            
            # Update tracker with detections from the current frame
            # Ensure detections_from_model is not empty and has necessary attributes if ByteTrack requires them
            tracked_detections = tracker.update_with_detections(detections=detections_from_model)

            # Filter detections based on confidence
            # Use tracked_detections for further processing
            if tracked_detections.tracker_id is not None and len(tracked_detections.tracker_id) > 0:
                # Apply confidence filter to the tracked detections
                confident_tracked_detections = tracked_detections[tracked_detections.confidence > confidence]

                if len(confident_tracked_detections) > 0: # If there are any detections after confidence filtering
                    # Generate labels for tracked objects (for annotation)
                    labels_1 = [f"{class_dict[cls_id]} {conf*100:.2f}%" 
                                for cls_id, conf in zip(
                                confident_tracked_detections.class_id, confident_tracked_detections.confidence)]
                    
                    # Annotate the frame with bounding boxes and labels
                    box_annotator.annotate(frame, detections=confident_tracked_detections)
                    label_annotator.annotate(frame, detections=confident_tracked_detections, labels=labels_1)

                    # --- START: Logic for max species counts ---
                    current_frame_species_counts = {}
                    for cls_id in confident_tracked_detections.class_id: # Use class_id from confident detections
                        species_name = class_dict[cls_id]
                        current_frame_species_counts[species_name] = current_frame_species_counts.get(species_name, 0) + 1
                    
                    # print(f"Frame {frame_number}: {current_frame_species_counts}") # Optional: print counts for each frame

                    for species_name, count in current_frame_species_counts.items():
                        if count > max_species_counts_overall.get(species_name, 0):
                            max_species_counts_overall[species_name] = count
                    # --- END: Logic for max species counts ---

            # Save the annotated frame to the output video file if result_filename is provided
            if result_filename and out is not None:
                out.write(frame)

    except Exception as e:
        print(f"An error occurred during video processing: {e}")

    finally:
        # Release resources
        if cap is not None:
            cap.release()
        if out is not None:
            out.release()
        if result_filename:
            print(f"Annotated video saved to {os.path.join(save_dir, result_filename)}")
        print(f"Video processing complete for {video_path}.")
        print(f"Maximum species counts for {os.path.basename(video_path)}: {max_species_counts_overall}")
    
    return max_species_counts_overall


if __name__ == '__main__':
    print("Predicting images...")
    image_tags = image_prediction("./test_images/crows_3.jpg", result_filename="crows_result3.jpg")
    # print(f"--------------{image_tags}--------------")

    # print("\nPredicting videos...")
    # # Test video prediction and get the max species counts
    # # Ensure you have a model file (e.g., model.pt) in the same directory or provide the correct path.
    # # You might need to create a dummy model.pt or use a pretrained one if you don't have it.
    # # For testing, you can create a dummy file named model.pt
    # if not os.path.exists("model.pt"):
    #     print("Warning: model.pt not found. Creating a dummy file for testing structure.")
    #     with open("model.pt", "w") as f:
    #         f.write("dummy model data") # YOLO will likely fail to load this, but the script structure can be tested.
    #                                     # For actual detection, a valid .pt file is needed.

    # if not os.path.exists("./test_videos/kingfisher.mp4"):
    #     print("Warning: ./test_videos/kingfisher.mp4 not found. Skipping video prediction.")
    # else:
    #     video_tags = video_prediction("./test_videos/kingfisher.mp4", result_filename='kingfisher_detected.mp4', model="./model.pt")
    #     print(f"Tags for kingfisher.mp4: {video_tags}")

    # video_prediction("./test_videos/kingfisher.mp4",result_filename='kingfisher_detected.mp4')