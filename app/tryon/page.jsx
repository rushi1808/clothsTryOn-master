
import { TryOnStudio } from '../../components/TryOnStudio';

export const metadata = {
  title: 'Try-On Studio | ClothsTryOn',
  description: 'AI-powered virtual try-on using Stable Diffusion, MediaPipe pose detection, and garment alignment.'
};

export default function TryOnPage() {
  return <TryOnStudio />;
}