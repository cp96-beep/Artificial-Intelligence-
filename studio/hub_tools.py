"""My Laptop, Benchmark, AI Catalog, Roadmap and Text engine choice."""
import common as c


def menu():
    import catalog
    import providers
    import sysinfo
    actions = [("My laptop specs", lambda: sysinfo.show_specs()),
               ("Run benchmark (speed tests)", sysinfo.run_benchmark),
               ("Benchmark history", sysinfo.show_history),
               ("AI Catalog - all models, engines, tools: requirements vs my laptop + install", catalog.browse),
               ("Choose text AI engine (Ollama, LM Studio, Jan, llama.cpp, Foundry Local...)", providers.choose_engine),
               ("Feature roadmap - choose what to build next", catalog.roadmap),
               ("Back", None)]
    while True:
        c.header("MY LAPTOP, BENCHMARK & AI CATALOG")
        k = c.choose("What do you want to do?", [a[0] for a in actions], 1)
        fn = actions[k][1]
        if fn is None:
            return
        try:
            fn()
        except KeyboardInterrupt:
            print("\n  Cancelled.")
        except Exception as e:
            print(f"\n  [X] {e}")
        c.pause()
