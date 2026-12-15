# Dùng kiểm thử biến hình khi khó xác định trực tiếp kết quả đúng

Với một số chương trình, ta biết đầu vào nhưng khó tính trước chính xác đầu ra mong đợi. Điều này thường gặp ở thuật toán tối ưu, xử lý dữ liệu lớn, mô phỏng, phân tích văn bản, xử lý ảnh, mô hình học máy hoặc hệ thống có nhiều bước tính toán. Nếu chỉ viết test bằng cách gọi chương trình rồi kiểm tra kết quả khác `null`, bộ kiểm thử gần như không xác nhận được chất lượng của kết quả.

**Kiểm thử biến hình** (*metamorphic testing*) giải quyết một phần khó khăn đó bằng cách kiểm tra quan hệ giữa kết quả của nhiều đầu vào có liên hệ với nhau. Thay vì cần biết chính xác kết quả của từng đầu vào, ta xác định một phép biến đổi đầu vào mà theo hợp đồng, kết quả phải giữ nguyên hoặc thay đổi theo một quy luật đã biết.

Ví dụ, khi kiểm tra thuật toán tìm đường ngắn nhất, có thể khó liệt kê trước đường đi tối ưu cho mọi đồ thị. Nhưng ta biết rằng thêm một cạnh nối hai đỉnh hoàn toàn tách biệt khỏi đồ thị hiện tại không được làm thay đổi khoảng cách ngắn nhất giữa hai đỉnh đang xét. Ta có thể kiểm tra quan hệ này mà không cần biết trước chính xác khoảng cách là bao nhiêu.

Trong Test-Driven Development (TDD), kiểm thử biến hình cung cấp một loại oracle (chuẩn xác định kết quả mong đợi) dựa trên quan hệ. Nó bổ sung cho kiểm thử theo ví dụ: ví dụ cụ thể bảo vệ các kết quả đã biết, còn quan hệ biến hình kiểm tra những quy luật rộng hơn khi đầu ra chính xác khó xác định.

## Oracle problem và ý tưởng kiểm thử biến hình

Một test thông thường cần có:

- Đầu vào cụ thể.
- Kết quả mong đợi được xác định độc lập.
- Assertion so sánh kết quả thực tế với expected.

Khó khăn xuất hiện khi không có cách đơn giản hoặc đáng tin cậy để tính expected. Chẳng hạn, một bộ tối ưu lịch làm việc có thể phải xét hàng nghìn ràng buộc. Ta có thể biết lịch đầu ra phải hợp lệ và có chi phí thấp, nhưng việc tự viết một thuật toán thứ hai để tính lịch tối ưu có thể tốn kém và dễ lặp lại cùng lỗi.

Kiểm thử biến hình không cần biết mọi đầu ra chính xác. Nó cần biết một **quan hệ biến hình** (*metamorphic relation*) phải đúng giữa đầu vào gốc, đầu vào đã biến đổi và kết quả tương ứng.

Một quy trình biến hình gồm bốn thành phần:

1. **Đầu vào gốc** (x): dữ liệu được đưa vào hệ thống.
2. **Phép biến đổi** (T): tạo đầu vào mới (T(x)) có quan hệ đã biết với (x).
3. **Đầu ra tương ứng**: chạy cùng chức năng với (x) và (T(x)), thu được (f(x)) và (f(T(x))).
4. **Quan hệ mong đợi** (R): quy định hai đầu ra phải giống nhau, đối xứng, tỷ lệ thuận, đơn điệu hoặc thỏa một điều kiện khác.

<escape>R(f(x), f(T(x))) = true</escape>

Đây là oracle quan hệ. Nó không nói rằng đầu ra nào cũng đúng; nó nói rằng nếu hệ thống xử lý đúng hai đầu vào có quan hệ đã xác định, các đầu ra phải tuân theo quy luật đó.

## Các thuật ngữ cần phân biệt

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| Đầu vào gốc (*source input*) | Dữ liệu ban đầu dùng để chạy hệ thống. | Đồ thị có các tuyến đường giữa A, B, C và D. |
| Đầu vào tiếp theo (*follow-up input*) | Đầu vào được tạo từ đầu vào gốc bằng phép biến đổi. | Đồ thị gốc được thêm một thành phần tách biệt. |
| Phép biến đổi (*transformation*) | Quy tắc tạo đầu vào tiếp theo. | Thêm một cạnh không nối vào các đỉnh đang xét. |
| Quan hệ biến hình (*metamorphic relation*) | Điều phải đúng giữa các đầu ra. | Khoảng cách ngắn nhất từ A đến D không đổi. |
| Oracle quan hệ | Assertion kiểm tra quan hệ giữa các đầu ra. | `assertEquals(distanceBefore, distanceAfter)`. |
| Phản ví dụ (*counterexample*) | Đầu vào làm quan hệ mong đợi bị vi phạm. | Thêm cạnh tách biệt nhưng khoảng cách A–D thay đổi. |

Một phép biến đổi chỉ có ý nghĩa khi nó giữ nguyên những điều kiện mà quan hệ dựa vào. Nếu thay đổi đầu vào làm thay đổi bản chất bài toán, quan hệ có thể không còn đúng. Vì vậy, cần viết rõ giả định và miền áp dụng của từng quan hệ.

## Các kiểu quan hệ biến hình phổ biến

### Quan hệ bất biến

Một phép biến đổi làm thay đổi cách biểu diễn nhưng không làm thay đổi ý nghĩa nghiệp vụ, do đó đầu ra phải giữ nguyên.

Ví dụ:

- Đảo thứ tự các cạnh trong một đồ thị không làm thay đổi khoảng cách đường đi ngắn nhất.
- Hoán vị các dòng hàng không làm thay đổi tổng đơn hàng nếu phép tính không phụ thuộc thứ tự.
- Thêm khoảng trắng dư vào truy vấn không làm thay đổi kết quả tìm kiếm nếu hợp đồng quy định hệ thống chuẩn hóa khoảng trắng.
- Thay đổi thứ tự thuộc tính trong JSON không làm thay đổi đối tượng sau khi parse.

### Quan hệ đối xứng

Đổi vị trí hai đầu vào trong một phép toán đối xứng phải giữ nguyên kết quả hoặc đảo kết quả theo quy luật đã biết.

Ví dụ, với khoảng cách trên đồ thị vô hướng:

[
d(A,B) = d(B,A)
]

Quan hệ này không áp dụng cho đồ thị có hướng, đường đi có quy tắc một chiều hoặc chi phí phụ thuộc hướng.

### Quan hệ tỷ lệ

Biến đổi đầu vào theo một hệ số đã biết khiến đầu ra thay đổi theo cùng hệ số hoặc một công thức xác định.

Ví dụ, nếu nhân mọi trọng số cạnh của một đồ thị với số nguyên dương (k), khoảng cách đường đi ngắn nhất cũng phải nhân với (k), miễn là không có tràn số và mọi trọng số đều được biến đổi nhất quán.

### Quan hệ đơn điệu

Thay đổi đầu vào theo một hướng nhất định không được khiến kết quả đi ngược chiều quy định.

Ví dụ:

- Thêm ràng buộc vào bài toán tối ưu không thể làm miền nghiệm khả thi rộng hơn.
- Tăng mức giới hạn chi phí tối đa không thể làm tập nghiệm được chấp nhận nhỏ đi, nếu các điều kiện khác giữ nguyên.
- Thêm một cạnh vào đồ thị có trọng số không âm không thể làm khoảng cách ngắn nhất giữa hai đỉnh tăng lên.

### Quan hệ idempotent

Áp dụng cùng phép chuẩn hóa lần thứ hai không làm thay đổi kết quả lần thứ nhất:

[
N(N(x)) = N(x)
]

Ví dụ, chuẩn hóa chuỗi, chuẩn hóa mã định danh hoặc sắp xếp dữ liệu theo một quy tắc xác định. Chỉ dùng quan hệ này khi hợp đồng thật sự yêu cầu kết quả sau chuẩn hóa đã ở dạng chuẩn.

### Quan hệ round-trip

Một thao tác chuyển đổi và thao tác nghịch đảo của nó phải khôi phục dữ liệu ban đầu hoặc một dạng chuẩn tương đương:

[
decode(encode(x)) = x
]

Quan hệ này phù hợp với serializer/deserializer, encoder/decoder hoặc chuyển đổi định dạng không mất dữ liệu trong miền được hỗ trợ. Nếu chuyển đổi có chuẩn hóa, hãy so sánh với dạng chuẩn được quy định thay vì đòi hỏi khôi phục nguyên văn.

## Ví dụ xuyên suốt: kiểm thử thuật toán tìm đường ngắn nhất

Giả sử ứng dụng cần tìm khoảng cách ngắn nhất giữa hai địa điểm trong một mạng đường đi. Đồ thị là vô hướng và mọi cạnh có trọng số dương. Thuật toán có thể là Dijkstra hoặc một cách triển khai khác; bài kiểm thử không cần biết thuật toán nội bộ.

Đồ thị gốc có các cạnh:

| Cạnh | Chi phí |
|---|---:|
| A–B | 4 |
| B–D | 6 |
| A–C | 3 |
| C–D | 9 |

Đường A–B–D có chi phí 10, còn A–C–D có chi phí 12. Với ví dụ nhỏ này, ta biết kết quả là 10. Nhưng với một đồ thị lớn có hàng nghìn đỉnh và nhiều cạnh, việc tự xác định expected cho mọi trường hợp sẽ rất khó.

Ta có thể xác định các quan hệ sau:

| Phép biến đổi đồ thị | Quan hệ mong đợi với khoảng cách A–D |
|---|---|
| Thêm cạnh giữa hai đỉnh mới X và Y, không nối với đồ thị gốc. | Không đổi. |
| Thêm cạnh A–D có chi phí lớn hơn khoảng cách hiện tại. | Không đổi. |
| Nhân tất cả trọng số với 3. | Khoảng cách cũng nhân 3. |
| Đảo thứ tự danh sách cạnh. | Không đổi. |
| Đổi nguồn và đích trong đồ thị vô hướng. | Không đổi. |

Các quan hệ này cho phép kiểm tra nhiều biến thể của cùng bài toán mà không phải tự tính đường đi tối ưu cho từng đồ thị.

## Mô hình dữ liệu và API trong Java

Ví dụ dùng Java 17 và JUnit 5. `RoutePlanner` là thành phần sản phẩm cần kiểm thử. Các kiểu đồ thị bên dưới chỉ mô tả dữ liệu test và các phép biến đổi đầu vào.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.OptionalLong;

record WeightedEdge(String from, String to, long cost) {
    WeightedEdge {
        if (from == null || to == null || from.equals(to) || cost <= 0) {
            throw new IllegalArgumentException("Invalid edge");
        }
    }
}

record WeightedGraph(List<WeightedEdge> edges) {
    WeightedGraph {
        edges = List.copyOf(edges);
    }

    WeightedGraph withEdge(WeightedEdge edge) {
        List<WeightedEdge> changed = new ArrayList<>(edges);
        changed.add(edge);
        return new WeightedGraph(changed);
    }

    WeightedGraph withAllCostsMultipliedBy(long factor) {
        if (factor <= 0) {
            throw new IllegalArgumentException("Factor must be positive");
        }
        return new WeightedGraph(edges.stream()
                .map(edge -> new WeightedEdge(
                        edge.from(), edge.to(), Math.multiplyExact(edge.cost(), factor)
                ))
                .toList());
    }

    WeightedGraph withReversedEdgeOrder() {
        List<WeightedEdge> changed = new ArrayList<>(edges);
        Collections.reverse(changed);
        return new WeightedGraph(changed);
    }
}

interface RoutePlanner {
    OptionalLong shortestDistance(
            WeightedGraph graph,
            String source,
            String destination
    );
}
```

Hợp đồng của ví dụ giả định đồ thị vô hướng, trọng số dương và kết quả là khoảng cách nhỏ nhất. `OptionalLong.empty()` có thể biểu diễn không có đường đi. Trong sản phẩm thực tế, kiểu dữ liệu và chính sách với đỉnh không tồn tại cần được xác định trong API.

## Viết test theo ví dụ làm mốc

Trước khi kiểm tra quan hệ, giữ một ví dụ nhỏ có expected đã biết. Nó giúp xác nhận fixture và API hoạt động theo một trường hợp dễ hiểu:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class RoutePlannerMetamorphicTest {
    private final RoutePlanner planner = new DijkstraRoutePlanner();

    private WeightedGraph baseGraph() {
        return new WeightedGraph(List.of(
                new WeightedEdge("A", "B", 4),
                new WeightedEdge("B", "D", 6),
                new WeightedEdge("A", "C", 3),
                new WeightedEdge("C", "D", 9)
        ));
    }

    @Test
    void findsKnownShortestDistanceForSmallGraph() {
        assertEquals(
                10L,
                planner.shortestDistance(baseGraph(), "A", "D").orElseThrow()
        );
    }
}
```

Test này là oracle cụ thể. Nó không đủ để xác nhận mọi đồ thị, nhưng tạo một mốc kiểm tra độc lập và dễ chẩn đoán. Các test biến hình tiếp theo bổ sung những quan hệ tổng quát.

## Kiểm thử quan hệ bất biến khi thêm thành phần tách biệt

Nếu thêm hai đỉnh mới chỉ nối với nhau, chúng không tạo ra đường đi mới giữa A và D. Khoảng cách phải giữ nguyên:

```java
@Test
void addingDisconnectedComponentDoesNotChangeExistingDistance() {
    WeightedGraph original = baseGraph();
    WeightedGraph transformed = original.withEdge(
            new WeightedEdge("X", "Y", 2)
    );

    long before = planner.shortestDistance(original, "A", "D").orElseThrow();
    long after = planner.shortestDistance(transformed, "A", "D").orElseThrow();

    assertEquals(before, after);
}
```

Test không cần hard-code khoảng cách 10 lần nữa. Nó kiểm tra quan hệ giữa hai lần chạy. Nếu thuật toán vô tình phụ thuộc vào thứ tự đỉnh, số cạnh hoặc cấu trúc dữ liệu, phép biến đổi có thể làm lộ lỗi.

Giả định quan trọng là X và Y hoàn toàn mới và không có cạnh nối chúng với các đỉnh trong đồ thị gốc. Nếu phép biến đổi vô tình nối X vào B, nó không còn là thành phần tách biệt và quan hệ bất biến này không áp dụng.

## Kiểm thử quan hệ khi thêm cạnh không tốt hơn đường hiện có

Nếu thêm một cạnh trực tiếp A–D có chi phí lớn hơn đường đi ngắn nhất hiện tại, đường mới không thể cải thiện kết quả. Khoảng cách tối ưu phải giữ nguyên:

```java
@Test
void addingMoreExpensiveDirectEdgeDoesNotChangeShortestDistance() {
    WeightedGraph original = baseGraph();
    long before = planner.shortestDistance(original, "A", "D").orElseThrow();

    WeightedGraph transformed = original.withEdge(
            new WeightedEdge("A", "D", before + 5)
    );
    long after = planner.shortestDistance(transformed, "A", "D").orElseThrow();

    assertEquals(before, after);
}
```

Quan hệ này kiểm tra rằng thuật toán không chọn một đường đắt hơn đường đã có. Nếu cạnh mới có chi phí thấp hơn, kết quả có thể giảm và test bất biến này không còn đúng. Vì vậy, giá trị cạnh được tạo dựa trên khoảng cách gốc, không dùng một hằng số tùy tiện có thể thấp hơn đường hiện tại.

## Kiểm thử quan hệ tỷ lệ

Khi mọi trọng số đều được nhân với cùng một hệ số dương, thứ tự tương đối giữa chi phí các đường không đổi. Đường tối ưu vẫn là đường tối ưu, và tổng chi phí của nó nhân với hệ số đó:

```java
@Test
void multiplyingEveryEdgeCostScalesShortestDistance() {
    WeightedGraph original = baseGraph();
    long factor = 3;
    WeightedGraph transformed = original.withAllCostsMultipliedBy(factor);

    long before = planner.shortestDistance(original, "A", "D").orElseThrow();
    long after = planner.shortestDistance(transformed, "A", "D").orElseThrow();

    assertEquals(Math.multiplyExact(before, factor), after);
}
```

Phép biến đổi dùng `Math.multiplyExact` để không âm thầm tràn số trong fixture. Với kiểu số thực, cần xác định tolerance tuyệt đối hoặc tương đối phù hợp với sai số tính toán. Không nên dùng một delta lớn đến mức che giấu lỗi thuật toán.

## Kiểm thử tính bất biến với thứ tự dữ liệu

Nếu danh sách cạnh chỉ là cách biểu diễn đồ thị và thứ tự khai báo không mang ý nghĩa, đảo thứ tự cạnh không được thay đổi khoảng cách:

```java
@Test
void reversingEdgeInsertionOrderDoesNotChangeDistance() {
    WeightedGraph original = baseGraph();
    WeightedGraph transformed = original.withReversedEdgeOrder();

    long before = planner.shortestDistance(original, "A", "D").orElseThrow();
    long after = planner.shortestDistance(transformed, "A", "D").orElseThrow();

    assertEquals(before, after);
}
```

Nếu implementation cho kết quả khác chỉ vì cạnh được khai báo theo thứ tự khác, có thể thuật toán đã phụ thuộc vào chi tiết biểu diễn thay vì cấu trúc đồ thị. Tuy nhiên, với một bài toán mà thứ tự đầu vào thực sự là ưu tiên nghiệp vụ, quan hệ này không đúng và không nên áp dụng.

## Kiểm thử tính đối xứng trong đồ thị vô hướng

Trong đồ thị vô hướng, mọi đường đi từ A đến D có thể đi ngược từ D về A với cùng tổng trọng số. Do đó:

```java
@Test
void shortestDistanceIsSymmetricForUndirectedGraph() {
    WeightedGraph graph = baseGraph();

    long forward = planner.shortestDistance(graph, "A", "D").orElseThrow();
    long backward = planner.shortestDistance(graph, "D", "A").orElseThrow();

    assertEquals(forward, backward);
}
```

Đây là một quan hệ biến hình khác vì phép biến đổi là hoán đổi nguồn và đích. Không áp dụng test này cho đồ thị có hướng hoặc chi phí đi và về khác nhau.

## Tổ chức các quan hệ trong một bộ kiểm thử

Các test trên kiểm tra những quan hệ độc lập. Một lớp test hoàn chỉnh có thể gồm:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class RoutePlannerMetamorphicTest {
    private final RoutePlanner planner = new DijkstraRoutePlanner();

    private WeightedGraph baseGraph() {
        return new WeightedGraph(List.of(
                new WeightedEdge("A", "B", 4),
                new WeightedEdge("B", "D", 6),
                new WeightedEdge("A", "C", 3),
                new WeightedEdge("C", "D", 9)
        ));
    }

    @Test
    void addingDisconnectedComponentPreservesDistance() {
        WeightedGraph graph = baseGraph();
        long expectedRelation = planner.shortestDistance(graph, "A", "D").orElseThrow();
        WeightedGraph changed = graph.withEdge(new WeightedEdge("X", "Y", 2));

        assertEquals(
                expectedRelation,
                planner.shortestDistance(changed, "A", "D").orElseThrow()
        );
    }

    @Test
    void scalingAllCostsScalesDistance() {
        WeightedGraph graph = baseGraph();
        long factor = 3;

        long original = planner.shortestDistance(graph, "A", "D").orElseThrow();
        long transformed = planner.shortestDistance(
                graph.withAllCostsMultipliedBy(factor), "A", "D"
        ).orElseThrow();

        assertEquals(original * factor, transformed);
    }

    @Test
    void edgeOrderDoesNotAffectDistance() {
        WeightedGraph graph = baseGraph();

        long original = planner.shortestDistance(graph, "A", "D").orElseThrow();
        long transformed = planner.shortestDistance(
                graph.withReversedEdgeOrder(), "A", "D"
        ).orElseThrow();

        assertEquals(original, transformed);
    }
}
```

Đây là mã minh họa các assertion quan hệ; trong dự án, có thể gộp các test vào cùng fixture hoặc tách theo nhóm quan hệ. Tránh tạo một test khổng lồ có nhiều phép biến đổi liên tiếp vì khi thất bại sẽ khó biết quan hệ nào bị vi phạm.

## Kết hợp kiểm thử biến hình với kiểm thử dựa trên thuộc tính

Kiểm thử dựa trên thuộc tính (*property-based testing*) sinh nhiều đầu vào. Kiểm thử biến hình xác định quan hệ giữa đầu vào gốc và đầu vào tiếp theo. Hai kỹ thuật có thể kết hợp: generator tạo một đồ thị hợp lệ, sau đó áp dụng một phép biến đổi được xác định và kiểm tra quan hệ giữa hai kết quả.

Ví dụ ở mức khái niệm:

```java
@Property
void addingDisconnectedEdgesPreservesShortestDistance(
        @ForAll("connectedGraphs") WeightedGraph graph,
        @ForAll("positiveCosts") long extraCost
) {
    String source = "A";
    String destination = "D";

    long original = planner.shortestDistance(graph, source, destination)
            .orElseThrow();
    WeightedGraph transformed = graph.withEdge(
            new WeightedEdge("NEW-1", "NEW-2", extraCost)
    );
    long after = planner.shortestDistance(transformed, source, destination)
            .orElseThrow();

    assertEquals(original, after);
}
```

Generator `connectedGraphs` phải bảo đảm A và D tồn tại và có đường đi; `NEW-1` và `NEW-2` phải là đỉnh mới chưa có trong đồ thị. Generator `positiveCosts` chỉ sinh trọng số dương. Nếu generator không bảo đảm các điều kiện này, test có thể thất bại do dữ liệu không thuộc miền mà quan hệ giả định.

Property-based testing trả lời câu hỏi “có bao nhiêu đầu vào được khảo sát và chúng được sinh thế nào?”. Metamorphic testing trả lời “khi biến đổi đầu vào theo cách này, quan hệ giữa các kết quả phải ra sao?”. Dùng cả hai giúp mở rộng số lượng trường hợp mà vẫn có oracle quan hệ rõ ràng.

## Các ví dụ biến hình trong những miền khác

### Tìm kiếm văn bản

Nếu hợp đồng quy định tìm kiếm không phân biệt chữ hoa/thường và chuẩn hóa khoảng trắng, các truy vấn `"red shoes"`, `"RED SHOES"` và `"  red   shoes  "` phải trả cùng tập kết quả và thứ tự xếp hạng. Phép biến đổi là thay đổi chữ hoa/thường hoặc khoảng trắng; quan hệ là kết quả không đổi.

Không áp dụng quan hệ này nếu tìm kiếm phân biệt chữ hoa/thường, hỗ trợ cú pháp có ý nghĩa từ khoảng trắng hoặc dùng dấu câu làm toán tử truy vấn. Phép biến đổi phải phù hợp với đặc tả tìm kiếm.

### Xử lý ảnh

Một hệ thống nhận dạng ảnh có thể được yêu cầu giữ nguyên nhãn dự đoán khi ảnh được thay đổi độ sáng rất nhẹ hoặc nén ở mức chất lượng nằm trong giới hạn hỗ trợ. Quan hệ có thể là nhãn chính không đổi, hoặc xác suất của nhãn nằm trong một khoảng chênh lệch được quy định.

Không giả định mọi phép xoay, crop, thay đổi màu hoặc resize đều phải giữ nguyên kết quả. Một phép biến đổi có thể làm mất thông tin quan trọng, thay đổi đối tượng hoặc thay đổi ngữ nghĩa của ảnh. Cần xác định rõ lớp dữ liệu, cường độ biến đổi và mức sai khác được chấp nhận.

### Phân tích số liệu

Nếu một hàm tính trung bình số học, hoán vị thứ tự các phần tử không được làm thay đổi kết quả toán học. Trong triển khai số thực, thứ tự cộng có thể gây sai số làm tròn khác nhau; quan hệ nên dùng tolerance phù hợp hoặc kiểu số có độ chính xác được quy định.

### Chuẩn hóa và chuyển đổi dữ liệu

Nếu hàm chuẩn hóa địa chỉ hoặc mã sản phẩm được định nghĩa là idempotent, chuẩn hóa hai lần phải cho cùng kết quả như một lần. Nếu serialize rồi deserialize một đối tượng không mất dữ liệu, kết quả phải tương đương đối tượng gốc theo các trường thuộc hợp đồng.

### Thuật toán tối ưu

Nếu một bài toán tối ưu được giải với cùng ràng buộc nhưng thêm một biến không tham gia vào mục tiêu hoặc ràng buộc, giá trị tối ưu phải giữ nguyên. Nếu thêm ràng buộc, tập nghiệm khả thi chỉ có thể giữ nguyên hoặc thu hẹp. Những quan hệ này cần giả định rõ biến mới không ảnh hưởng đến miền nghiệm và hàm mục tiêu.

## Cách chọn quan hệ biến hình đúng

Không nên nghĩ ra một phép biến đổi rồi mặc định kết quả phải giữ nguyên. Hãy xuất phát từ hợp đồng và các quy luật của miền nghiệp vụ.

Một quan hệ tốt có các đặc điểm:

- **Có căn cứ:** xuất phát từ quy tắc đã được xác nhận, định luật toán học hoặc đặc tính của miền dữ liệu.
- **Nêu rõ giả định:** mô tả điều kiện mà phép biến đổi phải giữ nguyên.
- **Có thể kiểm tra:** quan hệ giữa các đầu ra được diễn đạt bằng assertion cụ thể.
- **Đủ nhạy:** có khả năng phát hiện một số lỗi triển khai quan trọng.
- **Không lặp lại implementation:** không dùng lại cùng thuật toán để tự tính kết quả mong đợi.
- **Có phạm vi:** không áp dụng rộng hơn điều mà hợp đồng cam kết.

Ví dụ, “thêm một cạnh vào đồ thị không làm khoảng cách ngắn nhất tăng” chỉ đúng khi cạnh mới được thêm vào đồ thị, không thay thế hoặc xóa cạnh cũ, và mọi trọng số hợp lệ. Nếu cạnh mới có trọng số âm, thuật toán hoặc định nghĩa bài toán có thể không còn thỏa các giả định ban đầu.

Một quan hệ quá yếu cũng có thể bỏ lọt lỗi. Nếu chỉ kiểm tra “kết quả vẫn là số dương”, nhiều khoảng cách sai vẫn đạt. Hãy dùng quan hệ chính xác như “không đổi” hoặc “nhân đúng hệ số k” khi hợp đồng cho phép.

## Hạn chế và rủi ro của kiểm thử biến hình

Metamorphic testing không tự động bảo đảm tính đúng đắn. Nó chuyển vấn đề từ việc xác định từng expected sang việc xác định quan hệ đúng giữa nhiều lần chạy. Nếu quan hệ sai hoặc giả định không được bảo đảm, test có thể báo lỗi giả hoặc chấp nhận lỗi thật.

Một số rủi ro cần lưu ý:

- **Quan hệ sai:** ví dụ áp dụng tính đối xứng cho đồ thị có hướng.
- **Phép biến đổi không giữ miền hợp lệ:** tạo ra đầu vào mà hệ thống không có nghĩa vụ hỗ trợ.
- **Quan hệ quá yếu:** nhiều kết quả sai vẫn thỏa điều kiện.
- **Lỗi chung ở cả hai lần chạy:** cùng một bug có thể tạo ra hai kết quả sai nhưng vẫn giữ quan hệ.
- **Dữ liệu ngẫu nhiên khó tái hiện:** không lưu seed hoặc đầu vào gốc và biến thể.
- **Sai số số học:** so sánh bằng tuyệt đối trong thuật toán dấu phẩy động có thể gây test thất thường.
- **Tác dụng phụ giữa các lần chạy:** lần chạy đầu thay đổi trạng thái dùng chung, làm lần sau không còn độc lập.

Vì vậy, hãy kết hợp quan hệ biến hình với một số ví dụ có expected đã biết, kiểm tra bất biến độc lập, kiểm thử tích hợp ở ranh giới quan trọng và lưu dữ liệu gây lỗi. Với hệ thống có trạng thái, cần tạo fixture mới hoặc khôi phục trạng thái giữa các lần chạy để quan hệ không bị ảnh hưởng bởi lịch sử thực thi.

## So sánh với các kỹ thuật kiểm thử liên quan

| Kỹ thuật | Oracle hoặc cách đánh giá | Điểm khác biệt |
|---|---|---|
| Example-based testing | So sánh đầu ra với expected cụ thể. | Cần biết kết quả đúng cho từng ví dụ. |
| Property-based testing | Kiểm tra thuộc tính trên nhiều đầu vào được sinh. | Tập trung vào quy luật của từng đầu vào hoặc dữ liệu. |
| Metamorphic testing | Kiểm tra quan hệ giữa kết quả của đầu vào gốc và đầu vào đã biến đổi. | Hữu ích khi khó xác định từng đầu ra chính xác. |
| Differential testing | So sánh nhiều implementation hoặc phiên bản trên cùng đầu vào. | Cần một implementation tham chiếu hoặc nhiều hệ thống để đối chiếu. |
| Model-based testing | So sánh hành vi với mô hình hoặc máy trạng thái độc lập. | Tập trung vào chuỗi hành động và chuyển trạng thái. |

Các kỹ thuật có thể kết hợp. Ví dụ, property-based testing sinh đồ thị; metamorphic testing biến đổi từng đồ thị; differential testing so sánh hai thuật toán tìm đường; example-based testing giữ một số đồ thị nhỏ có expected đã biết.

## Quy trình TDD với kiểm thử biến hình

1. **Xác định hành vi khó có expected trực tiếp.** Mô tả chức năng và lý do việc tính expected cho mọi đầu vào không khả thi.
2. **Tìm quy luật của miền nghiệp vụ.** Xác định tính bất biến, đối xứng, tỷ lệ, đơn điệu, idempotent hoặc round-trip nếu có.
3. **Chốt giả định.** Ghi rõ loại dữ liệu, giới hạn, điều kiện và trường hợp mà quan hệ áp dụng.
4. **Chọn đầu vào gốc.** Dùng một fixture dễ hiểu và có thể tái lập.
5. **Định nghĩa phép biến đổi.** Tạo đầu vào tiếp theo chỉ thay đổi đúng yếu tố cần kiểm tra.
6. **Viết assertion quan hệ.** So sánh kết quả gốc với kết quả sau biến đổi, dùng tolerance hoặc quy tắc so sánh phù hợp.
7. **Chạy Red.** Xác nhận test thất bại khi quan hệ chưa được triển khai đúng hoặc khi tạo một lỗi mô phỏng.
8. **Triển khai và chạy Green.** Làm cho quan hệ được giữ trên miền dữ liệu hợp lệ.
9. **Mở rộng bằng generator.** Khi quan hệ đã rõ, sinh nhiều đầu vào gốc và phép biến đổi để khảo sát rộng hơn.
10. **Phân tích phản ví dụ.** Lưu đầu vào gốc, đầu vào biến đổi, seed và hai đầu ra; xác định lỗi nằm ở sản phẩm, phép biến đổi hay giả định.
11. **Bổ sung regression example.** Chuyển trường hợp gây lỗi thành test cụ thể nếu nó có ý nghĩa độc lập.
12. **Refactor và kiểm tra lại.** Giữ nguyên quan hệ và chạy cả test ví dụ lẫn test biến hình.

```mermaid
flowchart TD
    A[Chọn chức năng khó có expected trực tiếp] --> B[Xác định quy luật của miền]
    B --> C[Chốt giả định và miền áp dụng]
    C --> D[Tạo đầu vào gốc]
    D --> E[Áp dụng phép biến đổi]
    E --> F[Chạy hai đầu vào qua hệ thống]
    F --> G[Kiểm tra quan hệ giữa hai đầu ra]
    G --> H{Quan hệ bị vi phạm?}
    H -->|Có| I[Lưu phản ví dụ và điều tra]
    I --> J[Sửa sản phẩm hoặc điều chỉnh quan hệ có căn cứ]
    J --> G
    H -->|Không| K[Mở rộng generator và thêm ví dụ hồi quy]
    K --> L[Refactor và chạy lại]
```

## Những sai lầm thường gặp

- **Cho rằng metamorphic testing không cần oracle:** vẫn cần oracle quan hệ có căn cứ. Viết rõ quy luật mong đợi trước khi tạo test.
- **Chọn phép biến đổi tùy ý:** biến đổi có thể làm thay đổi ngữ nghĩa nên quan hệ không còn đúng. Xác định điều kiện bảo toàn.
- **Chỉ so sánh hai kết quả khác nhau hoặc giống nhau một cách máy móc:** quan hệ cần diễn đạt đúng mức thay đổi được quy định, không phải luôn luôn bằng nhau.
- **Bỏ qua expected cụ thể:** quan hệ có thể giữ nguyên dù cả hai kết quả đều sai. Giữ một số ví dụ có kết quả đã biết.
- **Lặp lại cùng logic trong test:** tự tính kết quả bằng thuật toán tương tự có thể sao chép lỗi. Dùng quan hệ độc lập hoặc nguồn tham chiếu khác.
- **Không ghi seed và dữ liệu gốc:** không thể tái hiện phản ví dụ. Lưu cả đầu vào gốc, đầu vào biến đổi và hai đầu ra.
- **So sánh số thực bằng equality tuyệt đối:** sai số làm tròn có thể gây thất bại không cần thiết. Chọn tolerance theo hợp đồng.
- **Dùng quan hệ ngoài phạm vi:** tính đối xứng không đúng với đồ thị có hướng; tính đơn điệu có thể sai khi có phí cố định hoặc giới hạn. Ghi rõ giả định.
- **Tạo test biến hình có tác dụng phụ:** lần chạy đầu làm thay đổi trạng thái cho lần sau. Cô lập fixture hoặc khôi phục trạng thái.
- **Dùng quá nhiều quan hệ khó hiểu:** test trở nên khó bảo trì. Ưu tiên quan hệ có giá trị cao, tên rõ và assertion ngắn.

## Checklist review kiểm thử biến hình

- [ ] Chức năng được chọn có khó xác định expected trực tiếp hoặc có miền đầu vào lớn.
- [ ] Quan hệ biến hình xuất phát từ hợp đồng, quy luật toán học hoặc kiến thức miền đã xác nhận.
- [ ] Đầu vào gốc và đầu vào tiếp theo đều thuộc miền hợp lệ.
- [ ] Phép biến đổi chỉ thay đổi yếu tố được mô tả và giữ các giả định cần thiết.
- [ ] Quan hệ giữa các đầu ra được diễn đạt bằng assertion cụ thể.
- [ ] Quan hệ đủ chặt để phát hiện lỗi quan trọng, không chỉ kiểm tra điều kiện quá rộng.
- [ ] Có một số test theo ví dụ với expected đã biết để làm mốc độc lập.
- [ ] So sánh số thực dùng tolerance phù hợp nếu cần.
- [ ] Trạng thái và tài nguyên được cô lập giữa các lần chạy.
- [ ] Seed, đầu vào gốc, đầu vào biến đổi và phản ví dụ được lưu khi test thất bại.
- [ ] Quan hệ không phụ thuộc vào chi tiết triển khai của hệ thống đang kiểm thử.
- [ ] Có integration hoặc differential test bổ sung ở những ranh giới quan trọng.

Kiểm thử biến hình giúp kiểm tra những hệ thống mà đầu ra chính xác khó xác định bằng cách dùng quan hệ đã biết giữa nhiều lần chạy. Khi phép biến đổi giữ đúng giả định, oracle quan hệ có thể phát hiện lỗi mà các ví dụ đơn lẻ bỏ sót. Kết hợp test theo ví dụ làm mốc, generator để mở rộng dữ liệu và quan hệ biến hình có căn cứ giúp TDD kiểm tra sâu hơn mà không phải xây dựng một implementation thứ hai chỉ để tính expected.
