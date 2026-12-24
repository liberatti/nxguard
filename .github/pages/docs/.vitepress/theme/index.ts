import DefaultTheme from 'vitepress/theme';
import { onMounted, watch, nextTick } from 'vue';
import { useRoute } from 'vitepress';
import mediumZoom, { type Zoom } from 'medium-zoom';
import './custom.css';

export default {
  extends: DefaultTheme,
  setup() {
    const route = useRoute();
    let zoom: Zoom | null = null;

    const initZoom = () => {
      if (zoom) {
        zoom.detach();
      }
      zoom = mediumZoom('.vp-doc img, .VPHero .image-src', {
        background: 'rgba(0, 27, 46, 0.88)',
        margin: 24
      });
    };

    onMounted(() => {
      initZoom();
    });

    watch(
      () => route.path,
      path => {
        nextTick(() => {
          initZoom();
          if (typeof window !== 'undefined' && typeof (window as unknown as { gtag?: (...args: unknown[]) => void }).gtag === 'function') {
            (window as unknown as { gtag: (...args: unknown[]) => void }).gtag('event', 'page_view', {
              page_path: path,
              page_title: document.title,
              page_location: window.location.href
            });
          }
        });
      }
    );
  }
};
