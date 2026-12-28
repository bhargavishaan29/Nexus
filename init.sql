--
-- PostgreSQL database dump
--

\restrict gz1Nkw412rCfk8lrskLhspOEWtWrApez4mr5GDJWgcgZbWlPdW20qqrdQDebyNK

-- Dumped from database version 18.7 (Ubuntu 18.7-0ubuntu0.26.04.1)
-- Dumped by pg_dump version 18.7 (Ubuntu 18.7-0ubuntu0.26.04.1)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: alerts; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.alerts (
    "time" timestamp with time zone,
    message text
);


--
-- Name: app_metrics; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.app_metrics (
    "time" timestamp with time zone,
    requests integer,
    failures integer,
    avg_seconds real
);


--
-- Name: metrics; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.metrics (
    "time" timestamp with time zone,
    cpu real,
    memory real,
    disk real,
    sent_bytes bigint,
    recv_bytes bigint
);


--
-- PostgreSQL database dump complete
--

\unrestrict gz1Nkw412rCfk8lrskLhspOEWtWrApez4mr5GDJWgcgZbWlPdW20qqrdQDebyNK

