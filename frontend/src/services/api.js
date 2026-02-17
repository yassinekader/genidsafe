import axios from 'axios';

const API_URL = 'http://localhost:8000/api';

export const api = {
    registerInfo: async (data) => {
        const payload = {
            first_name: data.firstName,
            last_name: data.lastName,
            email: data.email,
            dob: data.dob,
            id_number: data.idNumber
        };
        const response = await axios.post(`${API_URL}/register/info`, payload);
        return response.data;
    },

    uploadID: async (sessionId, file) => {
        const formData = new FormData();
        formData.append('session_id', sessionId);
        formData.append('file', file);

        // 5 min timeout for slow ML models
        const response = await axios.post(`${API_URL}/register/upload-id`, formData, {
            timeout: 300000
        });
        return response.data;
    },

    verifyVideo: async (sessionId, videoBlob) => {
        const formData = new FormData();
        formData.append('session_id', sessionId);
        // Create a file from blob
        const file = new File([videoBlob], "verification.webm", { type: 'video/webm' });
        formData.append('file', file);

        const response = await axios.post(`${API_URL}/register/verify-video`, formData, {
            timeout: 300000
        });
        return response.data;
    },

    analyzeDamage: async (sessionId, files) => {
        const formData = new FormData();
        formData.append('session_id', sessionId);
        Array.from(files).forEach(file => {
            formData.append('files', file);
        });
        const response = await axios.post(`${API_URL}/register/analyze-damage`, formData, {
            timeout: 120000 // 2 mins for standard GPU
        });
        return response.data;
    },

    uploadConstat: async (sessionId, file) => {
        const formData = new FormData();
        formData.append('session_id', sessionId);
        formData.append('file', file);
        const response = await axios.post(`${API_URL}/register/upload-constat`, formData);
        return response.data;
    },

    evaluateClaim: async (data) => {
        const response = await axios.post(`${API_URL}/register/evaluate-claim`, data, {
            timeout: 300000
        });
        return response.data;
    },

    getClaims: async (sessionId) => {
        const response = await axios.get(`${API_URL}/dashboard/claims/${sessionId}`);
        return response.data;
    },

    chatWithBot: async (sessionId, message) => {
        const response = await axios.post(`${API_URL}/chat`, {
            session_id: sessionId,
            message: message
        });
        return response.data;
    },

    // Admin & Auth
    login: async (formData) => {
        const data = new FormData();
        data.append('first_name', formData.first_name);
        data.append('last_name', formData.last_name);
        data.append('id_number', formData.id_number);

        const response = await axios.post(`${API_URL}/login`, data);
        return response.data;
    },

    adminLogin: async (username, password) => {
        const response = await axios.post(`${API_URL}/admin/login`, { username, password });
        return response.data;
    },

    adminGetClaims: async () => {
        const response = await axios.get(`${API_URL}/admin/claims`);
        return response.data;
    },

    verifyClaim: async (claimId, status) => {
        const response = await axios.post(`${API_URL}/admin/verify/${claimId}`, { status });
        return response.data;
    },

    adminChat: async (message) => {
        const response = await axios.post(`${API_URL}/admin/chat`, { message });
        return response.data;
    }
};
