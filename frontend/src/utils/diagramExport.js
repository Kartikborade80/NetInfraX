import dagre from '@dagrejs/dagre';
import { toPng, toSvg } from 'html-to-image';
import { jsPDF } from 'jspdf';

export function autoLayoutElements(nodes, edges, direction = 'TB') {
  const graph = new dagre.graphlib.Graph();
  graph.setDefaultEdgeLabel(() => ({}));
  graph.setGraph({ rankdir: direction, ranksep: 90, nodesep: 65 });

  nodes.forEach((node) => {
    graph.setNode(node.id, { width: 195, height: 86 });
  });

  edges.forEach((edge) => {
    if (graph.hasNode(edge.source) && graph.hasNode(edge.target)) {
      graph.setEdge(edge.source, edge.target);
    }
  });

  dagre.layout(graph);

  return nodes.map((node) => {
    const pos = graph.node(node.id);
    return {
      ...node,
      position: {
        x: Math.round(pos.x - 97),
        y: Math.round(pos.y - 43),
      },
    };
  });
}

function triggerDownload(dataUrl, filename) {
  const link = document.createElement('a');
  link.download = filename;
  link.href = dataUrl;
  link.click();
}

export async function exportDiagramImage(element, name, format) {
  if (!element) throw new Error('Canvas container is not ready');
  const slug = (name || 'netinfrax-diagram').toLowerCase().replace(/[^a-z0-9]+/g, '-');

  if (format === 'svg') {
    const dataUrl = await toSvg(element, { backgroundColor: '#0b1120', cacheBust: true });
    triggerDownload(dataUrl, `${slug}.svg`);
    return;
  }

  const pngUrl = await toPng(element, {
    backgroundColor: '#0b1120',
    pixelRatio: 2,
    cacheBust: true,
  });

  if (format === 'png') {
    triggerDownload(pngUrl, `${slug}.png`);
    return;
  }

  if (format === 'pdf') {
    const rect = element.getBoundingClientRect();
    const orientation = rect.width >= rect.height ? 'landscape' : 'portrait';
    const pdf = new jsPDF({
      orientation,
      unit: 'px',
      format: [Math.max(rect.width, 600), Math.max(rect.height, 400)],
    });
    pdf.addImage(pngUrl, 'PNG', 0, 0, rect.width, rect.height);
    pdf.save(`${slug}.pdf`);
  }
}
