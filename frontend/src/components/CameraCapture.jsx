import React, { useRef, useState, useCallback } from 'react';
import Webcam from 'react-webcam';
import { Camera, Video, Square, RefreshCcw } from 'lucide-react';
import { motion } from 'framer-motion';

const CameraCapture = ({ onCapture, mode = 'photo', instruction, allowUpload = false, mimeType }) => {
    const webcamRef = useRef(null);
    const mediaRecorderRef = useRef(null);
    const fileInputRef = useRef(null);
    const [capturing, setCapturing] = useState(false);
    const [recordedChunks, setRecordedChunks] = useState([]);
    const [countdown, setCountdown] = useState(0);

    const handleFileUpload = (e) => {
        const file = e.target.files[0];
        if (file) {
            onCapture(file);
        }
    };

    const capturePhoto = useCallback(() => {
        const imageSrc = webcamRef.current.getScreenshot();
        fetch(imageSrc)
            .then(res => res.blob())
            .then(blob => {
                const file = new File([blob], "capture.jpg", { type: "image/jpeg" });
                onCapture(file);
            });
    }, [webcamRef, onCapture]);

    const startRecording = useCallback(() => {
        setCapturing(true);
        const options = { mimeType: mimeType || "video/webm" };

        try {
            mediaRecorderRef.current = new MediaRecorder(webcamRef.current.stream, options);
        } catch (e) {
            console.error("MimeType not supported, fallback to default", e);
            mediaRecorderRef.current = new MediaRecorder(webcamRef.current.stream);
        }

        mediaRecorderRef.current.addEventListener(
            "dataavailable",
            ({ data }) => {
                if (data.size > 0) {
                    setRecordedChunks((prev) => prev.concat(data));
                }
            }
        );
        mediaRecorderRef.current.start();

        // Auto stop after 5 seconds
        setCountdown(5);
        const interval = setInterval(() => {
            setCountdown(prev => {
                if (prev <= 1) {
                    clearInterval(interval);
                    return 0;
                }
                return prev - 1;
            });
        }, 1000);

        setTimeout(() => {
            if (mediaRecorderRef.current && mediaRecorderRef.current.state === "recording") {
                mediaRecorderRef.current.stop();
                setCapturing(false);
                clearInterval(interval);
            }
        }, 5000);

    }, [webcamRef]);

    React.useEffect(() => {
        if (!capturing && recordedChunks.length > 0) {
            const blob = new Blob(recordedChunks, { type: "video/webm" });
            onCapture(blob); // Send blob back
            setRecordedChunks([]);
        }
    }, [capturing, recordedChunks, onCapture]);

    return (
        <div className="flex flex-col items-center space-y-6 w-full animate-fade-in">
            <div className="relative rounded-xl overflow-hidden shadow-lg border border-slate-700 w-full max-w-md aspect-video bg-black">
                <Webcam
                    audio={mode === "video"}
                    ref={webcamRef}
                    screenshotFormat="image/jpeg"
                    className="w-full h-full object-cover"
                    videoConstraints={{ facingMode: "user" }}
                />

                {/* Professional Viewfinder Overlay */}
                <div className="absolute inset-0 pointer-events-none p-6">
                    <div className="w-full h-full border-2 border-white/30 rounded-lg relative">
                        {/* Corner Accents */}
                        <div className="absolute top-0 left-0 w-6 h-6 border-t-2 border-l-2 border-white" />
                        <div className="absolute top-0 right-0 w-6 h-6 border-t-2 border-r-2 border-white" />
                        <div className="absolute bottom-0 left-0 w-6 h-6 border-b-2 border-l-2 border-white" />
                        <div className="absolute bottom-0 right-0 w-6 h-6 border-b-2 border-r-2 border-white" />
                    </div>
                </div>

                {/* Status Pills */}
                <div className="absolute bottom-4 left-0 w-full flex justify-center">
                    <div className="bg-black/60 backdrop-blur-sm px-4 py-1.5 rounded-full text-xs font-medium text-white/90">
                        {instruction || "Align face within frame"}
                    </div>
                </div>

                {capturing && (
                    <div className="absolute top-4 right-4 flex items-center gap-2 bg-red-500/20 px-3 py-1 rounded-full backdrop-blur-sm border border-red-500/30">
                        <div className="w-2 h-2 bg-red-500 rounded-full animate-pulse" />
                        <span className="text-red-500 font-bold text-xs">{countdown}s</span>
                    </div>
                )}
            </div>

            <div className="flex gap-4">
                {mode === 'photo' ? (
                    <button
                        onClick={capturePhoto}
                        className="btn-primary flex items-center gap-2"
                    >
                        <Camera className="w-5 h-5" /> Take Photo
                    </button>
                ) : (
                    !capturing ? (
                        <button
                            onClick={startRecording}
                            className="btn-primary bg-slate-800 hover:bg-slate-700 border border-slate-600 flex items-center gap-2"
                        >
                            <Video className="w-5 h-5" /> Start Recording
                        </button>
                    ) : (
                        <div className="text-slate-400 text-sm animate-pulse">Recording in progress...</div>
                    )
                )}

                {allowUpload && mode === 'photo' && (
                    <>
                        <input
                            type="file"
                            ref={fileInputRef}
                            className="hidden"
                            accept="image/*"
                            onChange={handleFileUpload}
                        />
                        <button
                            onClick={() => fileInputRef.current.click()}
                            className="btn-secondary flex items-center gap-2"
                        >
                            <span className="text-sm">Upload File</span>
                        </button>
                    </>
                )}
            </div>
        </div>
    );
};

export default CameraCapture;
