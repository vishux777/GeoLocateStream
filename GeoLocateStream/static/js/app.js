/**
 * IPTracer Frontend JavaScript
 * Handles animations, interactions, and enhanced UX features
 */

// Optional GSAP integration (uncomment if GSAP CDN is added)
// import { gsap } from "gsap";

class IPTracerApp {
    constructor() {
        this.init();
    }

    init() {
        this.setupAnimations();
        this.setupCopyFunctionality();
        this.setupTooltips();
        this.setupKeyboardShortcuts();
        this.setupProgressiveLoading();
    }

    /**
     * Setup CSS animations and transitions
     */
    setupAnimations() {
        // Observe elements for entrance animations
        const observerOptions = {
            threshold: 0.1,
            rootMargin: '0px 0px -50px 0px'
        };

        const observer = new IntersectionObserver((entries) => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    entry.target.style.animationPlayState = 'running';
                }
            });
        }, observerOptions);

        // Observe result cards
        document.querySelectorAll('.result-card').forEach(card => {
            card.style.animationPlayState = 'paused';
            observer.observe(card);
        });

        // Smooth scrolling for anchor links
        document.querySelectorAll('a[href^="#"]').forEach(anchor => {
            anchor.addEventListener('click', (e) => {
                e.preventDefault();
                const target = document.querySelector(anchor.getAttribute('href'));
                if (target) {
                    target.scrollIntoView({
                        behavior: 'smooth',
                        block: 'start'
                    });
                }
            });
        });
    }

    /**
     * Setup copy to clipboard functionality
     */
    setupCopyFunctionality() {
        // Add copy button to code blocks
        document.querySelectorAll('pre code, .stCode pre').forEach((codeBlock) => {
            const copyButton = document.createElement('button');
            copyButton.innerHTML = '📋';
            copyButton.className = 'copy-btn';
            copyButton.title = 'Copy to clipboard';
            copyButton.style.cssText = `
                position: absolute;
                top: 8px;
                right: 12px;
                background: var(--primary-color);
                border: none;
                border-radius: 4px;
                padding: 4px 8px;
                cursor: pointer;
                font-size: 14px;
                opacity: 0.7;
                transition: all 0.2s ease;
                z-index: 10;
            `;

            copyButton.addEventListener('mouseenter', () => {
                copyButton.style.opacity = '1';
                copyButton.style.transform = 'scale(1.1)';
            });

            copyButton.addEventListener('mouseleave', () => {
                copyButton.style.opacity = '0.7';
                copyButton.style.transform = 'scale(1)';
            });

            copyButton.addEventListener('click', async () => {
                try {
                    const text = codeBlock.textContent.trim();
                    await navigator.clipboard.writeText(text);
                    
                    // Visual feedback
                    const originalContent = copyButton.innerHTML;
                    copyButton.innerHTML = '✅';
                    copyButton.style.background = 'var(--success-color)';
                    
                    setTimeout(() => {
                        copyButton.innerHTML = originalContent;
                        copyButton.style.background = 'var(--primary-color)';
                    }, 1500);
                    
                    this.showToast('Copied to clipboard!', 'success');
                } catch (err) {
                    console.error('Failed to copy text:', err);
                    this.showToast('Failed to copy text', 'error');
                }
            });

            // Position code block relatively
            const parent = codeBlock.parentElement;
            if (parent) {
                parent.style.position = 'relative';
                parent.appendChild(copyButton);
            }
        });
    }

    /**
     * Setup enhanced tooltips
     */
    setupTooltips() {
        const tooltips = document.querySelectorAll('[title], [data-tooltip]');
        
        tooltips.forEach(element => {
            let tooltip = null;
            
            element.addEventListener('mouseenter', (e) => {
                const tooltipText = element.getAttribute('title') || 
                                 element.getAttribute('data-tooltip');
                
                if (!tooltipText) return;
                
                // Remove default title to prevent double tooltips
                if (element.getAttribute('title')) {
                    element.setAttribute('data-original-title', tooltipText);
                    element.removeAttribute('title');
                }
                
                tooltip = document.createElement('div');
                tooltip.className = 'custom-tooltip';
                tooltip.textContent = tooltipText;
                tooltip.style.cssText = `
                    position: absolute;
                    background: var(--surface-color);
                    color: var(--text-primary);
                    padding: 8px 12px;
                    border-radius: 6px;
                    font-size: 12px;
                    border: 1px solid var(--border-color);
                    box-shadow: var(--shadow);
                    pointer-events: none;
                    z-index: 1001;
                    white-space: nowrap;
                    opacity: 0;
                    transform: translateY(10px);
                    transition: all 0.2s ease;
                `;
                
                document.body.appendChild(tooltip);
                
                // Position tooltip
                const rect = element.getBoundingClientRect();
                const tooltipRect = tooltip.getBoundingClientRect();
                
                tooltip.style.left = `${rect.left + (rect.width - tooltipRect.width) / 2}px`;
                tooltip.style.top = `${rect.top - tooltipRect.height - 8}px`;
                
                // Animate in
                requestAnimationFrame(() => {
                    tooltip.style.opacity = '1';
                    tooltip.style.transform = 'translateY(0)';
                });
            });
            
            element.addEventListener('mouseleave', () => {
                if (tooltip) {
                    tooltip.style.opacity = '0';
                    tooltip.style.transform = 'translateY(10px)';
                    setTimeout(() => {
                        if (tooltip && tooltip.parentNode) {
                            tooltip.parentNode.removeChild(tooltip);
                        }
                    }, 200);
                }
                
                // Restore original title
                const originalTitle = element.getAttribute('data-original-title');
                if (originalTitle) {
                    element.setAttribute('title', originalTitle);
                    element.removeAttribute('data-original-title');
                }
            });
        });
    }

    /**
     * Setup keyboard shortcuts
     */
    setupKeyboardShortcuts() {
        document.addEventListener('keydown', (e) => {
            // Ctrl/Cmd + K: Focus search input
            if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
                e.preventDefault();
                const searchInput = document.querySelector('input[placeholder*="IP address"]');
                if (searchInput) {
                    searchInput.focus();
                    searchInput.select();
                }
            }
            
            // Escape: Clear search focus
            if (e.key === 'Escape') {
                const activeElement = document.activeElement;
                if (activeElement && activeElement.tagName === 'INPUT') {
                    activeElement.blur();
                }
            }
        });
    }

    /**
     * Setup progressive loading effects
     */
    setupProgressiveLoading() {
        // Add skeleton loading for cards
        const addSkeletonLoader = (container) => {
            const skeleton = document.createElement('div');
            skeleton.className = 'skeleton-loader';
            skeleton.style.cssText = `
                background: linear-gradient(90deg, 
                    transparent,
                    rgba(255, 255, 255, 0.1),
                    transparent
                );
                background-size: 200% 100%;
                animation: skeleton-loading 1.5s ease-in-out infinite;
                border-radius: 8px;
                height: 20px;
                margin: 8px 0;
            `;
            
            return skeleton;
        };

        // CSS for skeleton animation
        if (!document.getElementById('skeleton-styles')) {
            const style = document.createElement('style');
            style.id = 'skeleton-styles';
            style.textContent = `
                @keyframes skeleton-loading {
                    0% { background-position: 200% 0; }
                    100% { background-position: -200% 0; }
                }
            `;
            document.head.appendChild(style);
        }
    }

    /**
     * Show toast notification
     */
    showToast(message, type = 'info', duration = 3000) {
        const toast = document.createElement('div');
        toast.className = `toast ${type}`;
        toast.textContent = message;
        
        // Position and show toast
        document.body.appendChild(toast);
        
        // Auto remove
        setTimeout(() => {
            toast.style.opacity = '0';
            toast.style.transform = 'translateX(100%)';
            setTimeout(() => {
                if (toast.parentNode) {
                    toast.parentNode.removeChild(toast);
                }
            }, 300);
        }, duration);
    }

    /**
     * Animate map marker drop (called from map component)
     */
    animateMarkerDrop(marker, delay = 300) {
        if (typeof L !== 'undefined' && marker) {
            // Add custom CSS class for animation
            const markerElement = marker.getElement();
            if (markerElement) {
                markerElement.style.animation = `markerDrop 0.6s ease-out ${delay}ms both`;
            }
        }
    }

    /**
     * Enhanced form validation with visual feedback
     */
    validateIPInput(input) {
        const value = input.trim();
        const ipv4Regex = /^(?:(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)$/;
        const ipv6Regex = /^(?:[0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}$/;
        const domainRegex = /^(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,}$/;
        
        return {
            isValid: ipv4Regex.test(value) || ipv6Regex.test(value) || domainRegex.test(value),
            type: ipv4Regex.test(value) ? 'ipv4' : 
                  ipv6Regex.test(value) ? 'ipv6' : 
                  domainRegex.test(value) ? 'domain' : 'invalid'
        };
    }

    /**
     * Add loading state to buttons
     */
    setButtonLoading(button, loading = true) {
        if (loading) {
            button.dataset.originalText = button.textContent;
            button.innerHTML = '⏳ Loading...';
            button.disabled = true;
            button.style.opacity = '0.7';
        } else {
            button.innerHTML = button.dataset.originalText || button.innerHTML;
            button.disabled = false;
            button.style.opacity = '1';
        }
    }

    /**
     * Format coordinates for display
     */
    formatCoordinates(lat, lon, precision = 4) {
        const formatDegree = (coord, isLongitude = false) => {
            const direction = isLongitude ? 
                (coord >= 0 ? 'E' : 'W') : 
                (coord >= 0 ? 'N' : 'S');
            return `${Math.abs(coord).toFixed(precision)}° ${direction}`;
        };
        
        return {
            formatted: `${formatDegree(lat)}, ${formatDegree(lon, true)}`,
            decimal: `${lat.toFixed(precision)}, ${lon.toFixed(precision)}`
        };
    }
}

// Initialize app when DOM is loaded
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
        window.ipTracerApp = new IPTracerApp();
    });
} else {
    window.ipTracerApp = new IPTracerApp();
}

// Expose utility functions globally for Streamlit integration
window.IPTracerUtils = {
    showToast: (message, type, duration) => {
        if (window.ipTracerApp) {
            window.ipTracerApp.showToast(message, type, duration);
        }
    },
    
    validateIP: (input) => {
        if (window.ipTracerApp) {
            return window.ipTracerApp.validateIPInput(input);
        }
        return { isValid: false, type: 'invalid' };
    },
    
    formatCoords: (lat, lon, precision) => {
        if (window.ipTracerApp) {
            return window.ipTracerApp.formatCoordinates(lat, lon, precision);
        }
        return { formatted: '', decimal: '' };
    }
};

// Optional GSAP animations (uncomment if GSAP is included)
/*
const initGSAPAnimations = () => {
    // Entrance animations for cards
    gsap.fromTo('.result-card', 
        { y: 50, opacity: 0 }, 
        { y: 0, opacity: 1, duration: 0.6, stagger: 0.1, ease: 'back.out(1.7)' }
    );
    
    // Header animation
    gsap.fromTo('.header', 
        { scale: 0.8, opacity: 0 }, 
        { scale: 1, opacity: 1, duration: 0.8, ease: 'elastic.out(1, 0.3)' }
    );
    
    // Button hover effects
    document.querySelectorAll('.stButton > button').forEach(button => {
        button.addEventListener('mouseenter', () => {
            gsap.to(button, { scale: 1.05, duration: 0.2, ease: 'power2.out' });
        });
        
        button.addEventListener('mouseleave', () => {
            gsap.to(button, { scale: 1, duration: 0.2, ease: 'power2.out' });
        });
    });
};

// Uncomment to enable GSAP animations
// initGSAPAnimations();
*/
