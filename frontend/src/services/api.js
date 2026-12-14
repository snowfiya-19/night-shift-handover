
import axios from "axios";

const API = axios.create({
    baseURL: "http://127.0.0.1:8000",
    timeout: 120000
});

export const getSummary = async () => {
    const response = await API.get("/api/summary");
    return response.data;
};

export const getIncidents = async () => {
    const response = await API.get("/api/incidents");
    return response.data;
};

export const getSleepingCells = async () => {
    const response = await API.get("/api/sleeping-cells");
    return response.data;
};

export const getHeatmap = async () => {
    const response = await API.get("/api/heatmap");
    return response.data;
};
