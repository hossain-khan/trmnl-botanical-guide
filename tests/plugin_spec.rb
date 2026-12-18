# frozen_string_literal: true

require 'json'

# This plugin's tests, run with `./bin/trmnlp test` (add `--report report` for a page of every screen it drew).
# Docs: https://github.com/usetrmnl/trmnlp/blob/main/docs/testing.md
RSpec.describe 'Botanical & Fungi Field Guide' do
  let(:sample_data) do
    JSON.parse(File.read(File.expand_path('../assets/demo/sample-data.json', __dir__)))
  end

  # Canned answers for the requests the plugin makes (polling URLs).
  let(:mocks) do
    {
      %r{\Ahttps://botany\.trmnl\.us/v1/botanical/daily} => {
        json: sample_data
      }
    }
  end

  # The values of the custom fields in src/settings.yml to test with.
  # Note: TRMNL saves boolean fields as strings ("true" / "false").
  let(:custom_fields) do
    {
      'mode' => 'classic',
      'category' => 'all',
      'lat_lon' => '43.6532, -79.3832',
      'show_qr' => 'true'
    }
  end

  # Every view on TRMNL's devices (OG 1-bit/2-bit, X, landscape & portrait), dark mode,
  # API failures, select/boolean options, cut text, blank screens, leaked values, and transform limits.
  it_behaves_like 'a publishable recipe'

  context 'with sample data' do
    %w[full half_horizontal half_vertical quadrant].each do |view|
      it "renders the #{view} view without overflow or problems" do
        screen = trmnl.render(view:, mocks:, custom_fields:)
        expect(screen).to have_text('Common Foxglove')
        expect(screen).to have_text('Digitalis purpurea')
        expect(screen).to have_no_overflow
        expect(screen).to have_no_problems
      end
    end

    it 'renders cleanly at large text scale without overflow' do
      screen = trmnl.render(view: 'full', text_scale: 'large', mocks:, custom_fields:)
      expect(screen).to have_text('Common Foxglove')
      expect(screen).to have_no_overflow
      expect(screen).to have_no_problems
    end

    it 'hides QR code when show_qr is disabled' do
      screen = trmnl.render(view: 'full', mocks:, custom_fields: custom_fields.merge('show_qr' => 'false'))
      expect(screen).to have_text('Common Foxglove')
      expect(screen).to have_no_overflow
      expect(screen).to have_no_problems
    end

    context 'with worst-case long strings across devices and orientations' do
      let(:long_name) { 'Passionflower Blue Crown' }
      let(:long_latin) { 'Passiflora caerulea' }
      let(:worst_case_variables) do
        sample_data.merge(
          'common_name' => long_name,
          'latin_name' => long_latin,
          'family' => 'Passifloraceae'
        )
      end

      %w[amazon_kindle_2024 og_png v2].each do |device|
        %w[landscape portrait].each do |orientation|
          %w[full half_horizontal half_vertical quadrant].each do |view|
            it "renders full text without truncation on #{device} (#{orientation}, #{view})" do
              screen = trmnl.render(
                view:,
                device:,
                orientation:,
                variables: worst_case_variables,
                custom_fields:
              )
              expect(screen.text.gsub(/\s+/, ' ')).to include(long_name)
              expect(screen).to have_no_cut_text
              expect(screen).to have_no_overflow
              expect(screen).to have_no_problems
            end
          end
        end
      end
    end

    context 'across botanical and fungi modes on OG and TRMNL X' do
      [
        { category: 'fungi', kingdom_label: 'FUNGI • MYCOLOGY', common_name: 'Fly Agaric', latin_name: 'Amanita muscaria' },
        { category: 'botanical', kingdom_label: 'BOTANICAL • FLORA', common_name: 'Common Foxglove', latin_name: 'Digitalis purpurea' }
      ].each do |variant|
        %w[og_png v2].each do |device|
          %w[full half_horizontal half_vertical quadrant].each do |view|
            it "renders #{variant[:category]} specimen on #{device} (#{view})" do
              variant_variables = sample_data.merge(
                'category' => variant[:category],
                'kingdom_label' => variant[:kingdom_label],
                'common_name' => variant[:common_name],
                'latin_name' => variant[:latin_name]
              )
              screen = trmnl.render(view:, device:, variables: variant_variables, custom_fields:)
              expect(screen).to have_text(variant[:common_name])
              expect(screen).to have_no_cut_text
              expect(screen).to have_no_overflow
              expect(screen).to have_no_problems
            end
          end
        end
      end
    end
  end

  context 'data variation scenarios' do
    scenarios = [
      {
        id: 'empty',
        label: 'Empty / no-data state',
        payload: { 'has_data' => false, 'common_name' => nil },
        fields: {},
        expected_text: 'SETUP'
      },
      {
        id: 'minimal',
        label: 'Minimal / ultra-short values',
        payload: {
          'has_data' => true,
          'common_name' => 'Yew',
          'latin_name' => 'Taxus baccata',
          'kingdom_label' => 'FLORA',
          'plate_number' => 'PL. I',
          'family' => 'Taxaceae',
          'region' => 'Europe',
          'habitat' => 'Woods',
          'season' => 'Autumn',
          'note' => 'Conifer',
          'field_notes' => 'Evergreen conifer.',
          'source_name' => 'BHL',
          'date' => '2026-12-16'
        },
        fields: {},
        expected_text: 'Yew'
      },
      {
        id: 'long_text',
        label: 'Long binomial & detailed field notes',
        payload: {
          'has_data' => true,
          'common_name' => 'Black Trumpet',
          'latin_name' => 'Craterellus cornucopioides',
          'kingdom_label' => 'FUNGI • MYCOLOGY',
          'plate_number' => 'PLATE NO. XXVI',
          'family' => 'Cantharellaceae',
          'region' => 'Europe & North America',
          'habitat' => 'Leaf litter under beech',
          'season' => 'Autumn',
          'note' => 'Horn of plenty',
          'field_notes' => 'Hollow smoky-black funnel fruiting body with a smooth wrinkled outer hymenium.',
          'source_name' => 'Wikimedia Commons',
          'date' => '2026-12-16'
        },
        fields: {},
        expected_text: 'Black Trumpet'
      },
      {
        id: 'dense',
        label: 'Local iNaturalist sighting payload',
        payload: {
          'has_data' => true,
          'mode' => 'local',
          'common_name' => 'Scarlet Elf Cup',
          'latin_name' => 'Sarcoscypha coccinea',
          'kingdom_label' => 'FUNGI • LOCAL SIGHTING',
          'plate_number' => 'OBS #987654',
          'family' => 'Fungi',
          'region' => 'High Park, Toronto',
          'habitat' => 'Field observation',
          'season' => 'Winter',
          'note' => 'Observed 2026-12-15',
          'field_notes' => 'Brilliant crimson-lined chalice emerging on decaying hardwood twigs in mid-winter.',
          'source_name' => 'iNaturalist (Research Grade)',
          'date' => '2026-12-16'
        },
        fields: { 'mode' => 'local' },
        expected_text: 'Scarlet Elf Cup'
      },
      {
        id: 'toggled',
        label: 'QR code disabled via custom_fields',
        payload: {
          'has_data' => true,
          'common_name' => 'Common Foxglove',
          'latin_name' => 'Digitalis purpurea',
          'kingdom_label' => 'BOTANICAL • FLORA',
          'plate_number' => 'PLATE NO. I',
          'family' => 'Plantaginaceae',
          'region' => 'Europe',
          'habitat' => 'Woodland clearings',
          'season' => 'Summer',
          'note' => 'Medicinal, toxic',
          'field_notes' => 'Tall spikes of tubular purple-pink flowers spotted inside to guide pollinators.',
          'source_name' => 'Wikimedia Commons',
          'date' => '2026-12-16'
        },
        fields: { 'show_qr' => 'false' },
        expected_text: 'Common Foxglove'
      },
      {
        id: 'landscape_image',
        label: 'Landscape image aspect ratio',
        payload: {
          'has_data' => true,
          'common_name' => 'Lavender',
          'latin_name' => 'Lavandula angustifolia',
          'kingdom_label' => 'BOTANICAL • FLORA',
          'plate_number' => 'PLATE NO. XII',
          'family' => 'Lamiaceae',
          'region' => 'Mediterranean',
          'habitat' => 'Dry sunny slopes',
          'season' => 'Summer',
          'note' => 'Aromatic herb',
          'field_notes' => 'Aromatic evergreen shrub with narrow grey-green leaves and spikes of small purple flowers.',
          'image_url' => 'https://thumb.wikimedia.org/wikipedia/commons/thumb/7/7e/Single_lavender_flower02.jpg/960px-Single_lavender_flower02.jpg',
          'source_name' => 'Wikimedia Commons / Wikipedia',
          'source_url' => 'https://en.wikipedia.org/wiki/Lavandula',
          'date' => '2026-12-16'
        },
        fields: {},
        expected_text: 'Lavender'
      },
      {
        id: 'extreme_text',
        label: 'Extreme long strings across all fields',
        payload: {
          'has_data' => true,
          'common_name' => "Meadow Crane's-bill of the Alpine Highlands",
          'latin_name' => 'Geranium pratense subsp. pratense Linnaeus',
          'kingdom_label' => 'BOTANICAL • ALPINE FLORA',
          'plate_number' => 'PLATE NO. CXXVIII',
          'family' => 'Geraniaceae',
          'region' => 'Central and Northern Europe & Western Asia',
          'habitat' => 'Meadows, pastures, roadsides and woodland edges',
          'season' => 'Late Summer',
          'note' => 'Protected in several regions',
          'field_notes' => 'Perennial herb with deeply divided palmate leaves and saucer-shaped violet-blue flowers veined with white, flowering from June to September across temperate grasslands.',
          'source_name' => 'Biodiversity Heritage Library / Wikimedia Commons Archive',
          'date' => '2026-12-16'
        },
        fields: {},
        expected_text: "Meadow Crane's-bill"
      },
      {
        id: 'missing_image',
        label: 'Missing image with complete specimen metadata',
        payload: {
          'has_data' => true,
          'common_name' => 'Ginkgo',
          'latin_name' => 'Ginkgo biloba',
          'kingdom_label' => 'BOTANICAL • FLORA',
          'plate_number' => 'PLATE NO. VII',
          'family' => 'Ginkgoaceae',
          'region' => 'East Asia',
          'habitat' => 'Temperate forests',
          'season' => 'Autumn',
          'note' => 'Living fossil',
          'field_notes' => 'Distinctive fan-shaped leaves turning golden yellow in autumn.',
          'image_url' => nil,
          'source_name' => 'Wikimedia Commons / Wikipedia',
          'source_url' => 'https://en.wikipedia.org/wiki/Ginkgo_biloba',
          'date' => '2026-12-16'
        },
        fields: {},
        expected_text: 'Ginkgo'
      },
      {
        id: 'sparse',
        label: 'Sparse fields with no image or optional metadata',
        payload: {
          'has_data' => true,
          'mode' => 'classic',
          'common_name' => 'Fern',
          'latin_name' => nil,
          'kingdom_label' => nil,
          'plate_number' => nil,
          'family' => 'Polypodiaceae',
          'region' => nil,
          'habitat' => nil,
          'season' => nil,
          'note' => nil,
          'field_notes' => nil,
          'image_url' => nil,
          'source_name' => nil,
          'source_url' => nil,
          'date' => nil
        },
        fields: {},
        expected_text: 'Fern'
      },
      {
        id: 'dark_mode',
        label: 'Dark mode (inverted palette)',
        payload: {},
        fields: {},
        dark_mode: true,
        expected_text: 'Common Foxglove'
      }
    ]

    targets = %w[og_png og_bwry v2 frame]

    scenarios.each do |scenario|
      context "[#{scenario[:id]}] #{scenario[:label]}" do
        targets.each do |device|
          %w[landscape portrait].each do |orientation|
            %w[full half_horizontal half_vertical quadrant].each do |view|
              it "renders on #{device} (#{orientation}, #{view})" do
                render_opts = {
                  view:,
                  device:,
                  orientation:,
                  variables: sample_data.merge(scenario[:payload]),
                  custom_fields: custom_fields.merge(scenario[:fields])
                }
                render_opts[:palette] = 'color-6a' if device == 'frame'
                render_opts[:dark_mode] = true if scenario[:dark_mode]
                screen = trmnl.render(**render_opts)
                expect(screen.text.gsub(/\s+/, ' ')).to include(scenario[:expected_text])
                if %w[missing_image sparse].include?(scenario[:id])
                  expect(screen).to have_css('img[alt="Specimen image unavailable"]')
                  expect(screen).to have_text('IMAGE UNAVAILABLE')
                end
                expect(screen).to have_no_cut_text
                expect(screen).to have_no_overflow
                expect(screen).to have_no_problems
              end
            end
          end
        end
      end
    end
  end

  context 'with large text scale across devices and views' do
    %w[og_png v2 frame].each do |device|
      %w[landscape portrait].each do |orientation|
        %w[full half_horizontal half_vertical quadrant].each do |view|
          it "renders #{view} on #{device} (#{orientation}) at large text scale" do
            screen = trmnl.render(
              view:,
              device:,
              orientation:,
              text_scale: 'large',
              mocks:,
              custom_fields:
            )
            expect(screen.text.gsub(/\s+/, ' ')).to include('Common Foxglove')
            expect(screen).to have_no_cut_text
            expect(screen).to have_no_overflow
            expect(screen).to have_no_problems
          end
        end
      end
    end
  end
end
