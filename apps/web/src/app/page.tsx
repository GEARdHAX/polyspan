import { pageMetadata } from '@/lib/metadata';
import { absoluteUrl, site } from '@/lib/site';
import { Community } from '@/sections/Community';
import { Features } from '@/sections/Features';
import { GetStarted } from '@/sections/GetStarted';
import { Hero } from '@/sections/Hero';
import { HowItWorks } from '@/sections/HowItWorks';
import { Safety } from '@/sections/Safety';
import { Status } from '@/sections/Status';
import { WhatItIs } from '@/sections/WhatItIs';

export const metadata = pageMetadata({ description: site.description, path: '/' });

// Structured data: only facts that are true today (free, open-source source code under MIT).
const structuredData = {
  '@context': 'https://schema.org',
  '@type': 'SoftwareSourceCode',
  name: site.name,
  description: site.description,
  codeRepository: site.repoUrl,
  programmingLanguage: 'Python',
  license: 'https://opensource.org/licenses/MIT',
  ...(absoluteUrl('/') ? { url: absoluteUrl('/') } : {}),
};

export default function Home() {
  return (
    <>
      <script
        type="application/ld+json"
        // JSON.stringify output of a constant object; "<" is escaped so it cannot close the script element.
        dangerouslySetInnerHTML={{ __html: JSON.stringify(structuredData).replace(/</g, '\\u003c') }}
      />
      <Hero />
      <WhatItIs />
      <HowItWorks />
      <Features />
      <Safety />
      <Status />
      <GetStarted />
      <Community />
    </>
  );
}
