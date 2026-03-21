def show_tsp_dashboard(fitness_history: list[tuple[int, float]]):
    """Abre uma janela Pygame com grafico de fitness por geracao."""
    try:
        import pygame
    except ImportError:
        print("Pygame nao instalado. Execute: pip install pygame")
        return

    if not fitness_history:
        print("Sem dados para visualizacao.")
        return

    pygame.init()
    width, height = 1280, 720
    screen = pygame.display.set_mode((width, height))
    pygame.display.set_caption("TSP - Evolucao do Fitness")
    clock = pygame.time.Clock()

    font = pygame.font.SysFont("arial", 16)
    small_font = pygame.font.SysFont("arial", 13)

    graph_panel = pygame.Rect(20, 20, 1240, 680)
    graph_area = pygame.Rect(graph_panel.x + 60, graph_panel.y + 40, graph_panel.width - 90, graph_panel.height - 90)

    gens = [g for g, _ in fitness_history]
    fits = [f for _, f in fitness_history]
    min_fit, max_fit = min(fits), max(fits)
    span_fit = max(max_fit - min_fit, 1e-9)
    min_gen, max_gen = min(gens), max(gens)
    span_gen = max(max_gen - min_gen, 1)

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

        screen.fill((245, 247, 250))

        # Painel do grafico fitness.
        pygame.draw.rect(screen, (230, 235, 242), graph_panel, border_radius=8)
        pygame.draw.rect(screen, (160, 170, 185), graph_panel, width=1, border_radius=8)
        screen.blit(font.render("Geracoes x Fitness", True, (40, 50, 70)), (graph_panel.x + 12, graph_panel.y + 10))

        pygame.draw.line(
            screen,
            (120, 120, 130),
            (graph_area.x, graph_area.bottom),
            (graph_area.right, graph_area.bottom),
            2,
        )
        pygame.draw.line(
            screen,
            (120, 120, 130),
            (graph_area.x, graph_area.y),
            (graph_area.x, graph_area.bottom),
            2,
        )

        # Linhas guia horizontais com valores de fitness (eixo Y).
        y_ticks = 6
        for i in range(y_ticks + 1):
            tick_ratio = i / y_ticks
            y = graph_area.bottom - int(tick_ratio * graph_area.height)
            tick_value = min_fit + (tick_ratio * span_fit)

            pygame.draw.line(
                screen,
                (200, 205, 215),
                (graph_area.x, y),
                (graph_area.right, y),
                1,
            )

            tick_label = small_font.render(f"{tick_value:.0f}", True, (80, 80, 90))
            screen.blit(tick_label, (graph_area.x - 42, y - 7))

        last_point = None
        for generation, fitness in fitness_history:
            px = graph_area.x + int(((generation - min_gen) / span_gen) * graph_area.width)
            py = graph_area.bottom - int(((fitness - min_fit) / span_fit) * graph_area.height)
            if last_point is not None:
                pygame.draw.line(screen, (35, 122, 190), last_point, (px, py), 2)
            last_point = (px, py)

        screen.blit(small_font.render("Geracoes", True, (70, 70, 80)), (graph_area.centerx - 30, graph_area.bottom + 10))
        screen.blit(small_font.render(f"min {min_fit:.2f}", True, (70, 70, 80)), (graph_area.x + 5, graph_area.bottom + 30))
        screen.blit(small_font.render(f"max {max_fit:.2f}", True, (70, 70, 80)), (graph_area.right - 100, graph_area.bottom + 30))

        pygame.display.flip()
        clock.tick(30)

    pygame.quit()
