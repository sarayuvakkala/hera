import type { StaticImageData } from "next/image";
import heroRider from "@/public/images/hero-rider.webp";
import womenInAuto from "@/public/images/women-in-auto.webp";
import bengaluruNight from "@/public/images/bengaluru-night.webp";
import autoDriver from "@/public/images/auto-driver.webp";
import callHome from "@/public/images/call-home.webp";

/** Photos from Pexels (free to use). Credits are shown in the landing page footer. */
export interface Photo {
  src: StaticImageData;
  alt: string;
  by: string;
  url: string;
}

export const PHOTOS = {
  heroRider: {
    src: heroRider,
    alt: "A young woman in a red and white dress smiling, holding her phone on a quiet street",
    by: "Anindita Chatterjee",
    url: "https://www.pexels.com/photo/young-woman-in-traditional-dress-outdoors-34623289/",
  },
  womenInAuto: {
    src: womenInAuto,
    alt: "Two women in bright yellow dupattas riding in the back of an auto-rickshaw",
    by: "G star Media",
    url: "https://www.pexels.com/photo/women-in-traditional-attire-riding-yellow-auto-rickshaw-33135795/",
  },
  bengaluruNight: {
    src: bengaluruNight,
    alt: "A Bengaluru street at night under strings of festival lights",
    by: "Umar Andrabi",
    url: "https://www.pexels.com/photo/vibrant-night-scene-in-bangalore-s-busy-street-29578401/",
  },
  autoDriver: {
    src: autoDriver,
    alt: "A driver in a green and yellow auto-rickshaw parked in front of an orange house",
    by: "Sayantan Ganguly",
    url: "https://www.pexels.com/photo/colorful-auto-rickshaw-in-vibrant-indian-street-37991386/",
  },
  callHome: {
    src: callHome,
    alt: "A smiling woman in a yellow kurta talking on her phone",
    by: "shiva rijal",
    url: "https://www.pexels.com/photo/young-woman-in-traditional-dress-using-smartphone-33824979/",
  },
} satisfies Record<string, Photo>;
