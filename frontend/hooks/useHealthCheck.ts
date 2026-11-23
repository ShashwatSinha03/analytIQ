"use client";

import { useEffect, useState, useCallback } from "react";
import { HealthResponse } from "@/types/api";
import { fetchHealth, ApiClientError } from "@/lib/api";

export function useHealthCheck() {
  const [data, setData] = useState<HealthResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const check = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await fetchHealth();
      setData(response);
    } catch (err) {
      if (err instanceof ApiClientError) {
        setError(`${err.message} (${err.code || "ERR"})`);
      } else if (err instanceof Error) {
        setError(err.message);
      } else {
        setError("Unknown communication failure");
      }
      setData(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    check();
  }, [check]);

  return { data, loading, error, refetch: check };
}
