"""Streamlit web dashboard for Ingress Canary Manager."""
import streamlit as st
import time
from icm.config import ConfigManager
from icm.release import ReleaseManager
from icm.traffic import TrafficController
from icm.analysis import AnalysisRunner

st.set_page_config(page_title="Ingress Canary Manager", page_icon="Traffic Light", layout="wide")
st.title("Traffic Light Ingress Canary Manager")
st.caption("GitOps-ready canary release management for Kubernetes")


def get_managers():
    cfg = ConfigManager().load("config.yaml")
    ns = st.session_state.get("namespace", "default")
    return cfg, ReleaseManager(cfg, ns), TrafficController(cfg, ns), AnalysisRunner(cfg, ns)


st.sidebar.header("Configuration")
namespace = st.sidebar.text_input("Namespace", value="default", key="namespace")
if st.sidebar.button("Reload Config"):
    st.rerun()

st.header("Overview")
try:
    cfg, rm, tc, ar = get_managers()
    releases = rm.list_releases()
    col1, col2, col3 = st.columns(3)
    col1.metric("Total Releases", len(releases))
    col2.metric("Namespace", namespace)
    col3.metric("Ingress Controller", cfg.get("ingress", {}).get("controller", "nginx"))
except Exception as e:
    st.warning(f"Cannot connect to cluster: {e}")
    st.info("Make sure kubectl is configured and you have access to the target namespace.")
    st.stop()

st.header("Canary Releases")
if not releases:
    st.info("No canary releases found in this namespace.")
else:
    for r in releases:
        name = r["name"]
        try:
            info = rm.get_release_info(name)
            weight = info.get("weight", 0)
            with st.expander(f"[bold]{name}[/bold] -- {weight}% canary", expanded=False):
                col_a, col_b = st.columns(2)
                col_a.metric("Canary Weight", f"{weight}%")
                col_b.metric("Stable Replicas", info.get("stable_replicas", 0))
                st.write(f"**Canary Image:** `{info.get('canary_image', '---')}`")
                st.write(f"**Stable Image:** `{info.get('stable_image', '---')}`")
                new_weight = st.slider("Canary Weight", 0, 100, weight, key=f"slider_{name}")
                if st.button("Apply Weight", key=f"apply_{name}"):
                    rm.set_weight(name, new_weight)
                    st.success(f"Weight set to {new_weight}%")
                    time.sleep(1)
                    st.rerun()
                st.subheader("Traffic Rules")
                col_h, col_c = st.columns(2)
                hdr = col_h.text_input("Header (HeaderName:Value)", "", key=f"hdr_{name}")
                ckr = col_c.text_input("Cookie (CookieName:Value)", "", key=f"ck_{name}")
                if st.button("Apply Traffic Rules", key=f"traffic_{name}"):
                    tc.set_split(name, weight, header=hdr, cookie=ckr)
                    st.success("Traffic rules updated")
                    time.sleep(1)
                    st.rerun()
                col_p, col_rb, col_del = st.columns(3)
                if col_p.button("Promote +10%", key=f"promo_{name}"):
                    new_w = min(weight + 10, 100)
                    rm.set_weight(name, new_w)
                    st.success(f"Promoted to {new_w}%")
                    time.sleep(1)
                    st.rerun()
                if col_rb.button("Rollback", key=f"rb_{name}"):
                    rm.set_weight(name, 0)
                    st.warning("Canary rolled back to 0%")
                    time.sleep(1)
                    st.rerun()
                if col_del.button("Delete Release", key=f"del_{name}"):
                    rm.delete_release(name)
                    st.error(f"Release {name} deleted")
                    time.sleep(1)
                    st.rerun()
        except Exception as e:
            st.error(f"Error loading release {name}: {e}")

st.header("Canary Analysis")
release_names = [r["name"] for r in releases]
analyze_name = st.selectbox("Select Release", release_names) if release_names else None
if analyze_name and st.button("Run Analysis"):
    try:
        _, _, _, ar_runner = get_managers()
        results = ar_runner.run_analysis(analyze_name, count=3)
        st.write("Analysis Results:")
        for r in results:
            icon = "PASS" if r.passed else "FAIL"
            st.markdown(f"- **{r.metric}**: {r.value:.2f} (threshold: {r.threshold:.2f}) -- {icon}")
    except Exception as e:
        st.error(f"Analysis failed: {e}")

st.header("GitOps: Render Ingress YAML")
render_name = st.selectbox("Release", release_names) if release_names else None
render_weight = st.slider("Canary Weight", 0, 100, 20, key="render_weight")
if render_name and st.button("Generate YAML"):
    try:
        cfg, rm_yaml, _, _ = get_managers()
        yaml_content = rm_yaml.render_ingress(render_name, render_weight)
        st.code(yaml_content, language="yaml")
        st.download_button(
            "Download canary-ingress.yaml",
            data=yaml_content,
            file_name=f"canary-{render_name}-weight-{render_weight}.yaml",
            mime="text/yaml",
        )
    except Exception as e:
        st.error(f"Render failed: {e}")
