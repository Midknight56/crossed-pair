// The short address. The page is static files; only the server calls come here and go straight to the one PairEngine.
// Files that look private do not exist in this project: tools/build_pages.py leaves /_p out.
export default {
  async fetch(request, env) {
    return env.PAIR.get(env.PAIR.idFromName("one")).fetch(request);
  },
};
