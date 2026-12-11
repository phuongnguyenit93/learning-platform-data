# Bridge và Composite: áp dụng cùng backend triển khai cho cấu trúc đối tượng dạng cây

**Bridge (Cầu nối)** và **Composite (Hợp thành)** giải quyết hai vấn đề khác nhau nhưng có thể phối hợp trong cùng một thiết kế. Composite tổ chức các đối tượng thành cấu trúc cây để Client làm việc thống nhất với đối tượng đơn lẻ và nhóm đối tượng. Bridge tách abstraction khỏi backend triển khai để mỗi phía có thể thay đổi độc lập.

Khi kết hợp hai mẫu, ta có thể xây dựng một cây đối tượng đồ họa gồm hình tròn, hình chữ nhật và các nhóm hình, đồng thời dùng chung một backend như renderer vector hoặc renderer raster cho toàn bộ cây. Composite chịu trách nhiệm quản lý quan hệ cha-con và duyệt cây. Bridge chịu trách nhiệm chuyển các thao tác vẽ từ abstraction sang Implementor tương ứng.

## 1. Hai mẫu đảm nhiệm hai chiều khác nhau

Hãy xét ứng dụng dựng cảnh đồ họa. Một cảnh có thể chứa nhiều hình đơn lẻ và nhóm hình lồng nhau. Client muốn gọi `draw()` trên gốc cây mà không cần phân biệt đối tượng đó là một hình hay một nhóm. Đây là bài toán Composite.

Đồng thời, cùng một cảnh có thể được vẽ bằng backend vector, raster hoặc backend của một nền tảng khác. Ta không muốn tạo các lớp như `VectorCircle`, `RasterCircle`, `VectorRectangle`, `RasterRectangle`, rồi tiếp tục nhân đôi các lớp nhóm. Đây là bài toán Bridge.

| Mẫu | Trách nhiệm trong ví dụ |
|---|---|
| Composite | Tạo cây `Graphic`, quản lý danh sách con và chuyển tiếp `draw()` đến từng phần tử. |
| Bridge | Tách các loại `Graphic` khỏi cách vẽ cụ thể qua interface `Renderer`. |
| Client | Làm việc với gốc cây qua component chung, không cần biết loại node hay backend cụ thể. |
| Composition root | Chọn một renderer và truyền cùng backend đó vào các node trong cây. |

## 2. Cấu trúc vai trò khi kết hợp Bridge và Composite

Trong thiết kế này, `Graphic` là component chung của Composite và đồng thời là Abstraction của Bridge. Các lớp `Circle`, `Rectangle` và `GraphicGroup` là các biến thể của abstraction. `Renderer` là Implementor; `VectorRenderer` và `RasterRenderer` là Concrete Implementor.

```mermaid
classDiagram
    class Graphic {
        <<Component / Abstraction>>
        -Renderer renderer
        +draw()
    }
    class Circle {
        <<Leaf / Refined Abstraction>>
        -radius
        +draw()
    }
    class Rectangle {
        <<Leaf / Refined Abstraction>>
        -width
        -height
        +draw()
    }
    class GraphicGroup {
        <<Composite / Refined Abstraction>>
        -List~Graphic~ children
        +add(Graphic)
        +remove(Graphic)
        +draw()
    }
    class Renderer {
        <<Implementor>>
        +beginGroup()
        +endGroup()
        +drawCircle(int)
        +drawRectangle(int,int)
    }
    class VectorRenderer {
        <<Concrete Implementor>>
    }
    class RasterRenderer {
        <<Concrete Implementor>>
    }
    Graphic <|-- Circle
    Graphic <|-- Rectangle
    Graphic <|-- GraphicGroup
    GraphicGroup o--> Graphic : children
    Graphic o--> Renderer : delegates
    Renderer <|.. VectorRenderer
    Renderer <|.. RasterRenderer
```

`GraphicGroup` quản lý cây con theo Composite. Mỗi node dùng cùng một hợp đồng `Renderer` theo Bridge. Trong ví dụ, nhóm cũng gọi `beginGroup()` và `endGroup()` để backend có thể thiết lập hoặc khôi phục ngữ cảnh nhóm, chẳng hạn trạng thái biến đổi hoặc mức lồng nhau.

## 3. Vì sao không tạo lớp cho từng cặp node và backend?

Nếu có `m` loại node đồ họa và `n` backend, cách thiết kế ghép cứng có thể tạo đến `m × n` lớp triển khai. Nếu Composite cũng được nhân đôi theo backend, ta có thể có các lớp `VectorGroup`, `RasterGroup`, `VectorCircle`, `RasterCircle` và nhiều biến thể tương tự.

Bridge tách hai chiều:

- Phía abstraction chứa các node như `Circle`, `Rectangle`, `GraphicGroup`.
- Phía implementation chứa backend như `VectorRenderer`, `RasterRenderer`.

Khi thêm `Triangle`, ta thêm một loại node và phương thức tương ứng trong contract nếu cần. Khi thêm `SvgRenderer`, ta thêm một Concrete Implementor. Không cần tạo `SvgTriangle`, `SvgCircle` hoặc `SvgGroup` nếu các trách nhiệm đã được tách đúng.

Composite vẫn tạo ra số lượng đối tượng theo cấu trúc cây. Bridge không làm cây nhỏ hơn; nó giảm số lớp cần viết để biểu diễn các tổ hợp giữa loại node và backend.

## 4. Thiết kế Implementor contract cho backend vẽ

Contract cần mô tả những thao tác mà các abstraction cần. Trong ví dụ này, backend cần vẽ hình tròn, hình chữ nhật và quản lý phạm vi nhóm:

```java
interface Renderer {
    void beginGroup();
    void endGroup();
    void drawCircle(int radius);
    void drawRectangle(int width, int height);
}
```

`beginGroup()` và `endGroup()` biểu diễn phạm vi của một nhóm. Backend có thể dùng chúng để tăng/giảm mức lồng nhau, lưu/khôi phục trạng thái hoặc nhóm lệnh vẽ. Nếu backend không cần xử lý nhóm, nó vẫn có thể hiện thực hai phương thức này như thao tác rỗng, miễn là contract xác định rõ ngữ nghĩa.

Không nên đưa kiểu dữ liệu riêng của một thư viện đồ họa cụ thể vào contract nếu abstraction không cần nó. Ví dụ, `Renderer` không nên yêu cầu `android.graphics.Canvas` nếu một backend Java desktop hoặc một renderer giả lập cũng cần triển khai cùng interface.

## 5. Ví dụ Java hoàn chỉnh

Ví dụ sau có thể lưu thành `BridgeCompositeExample.java`. Một cây đồ họa được tạo bằng Composite. Mỗi node giữ cùng một đối tượng `Renderer` bằng composition. `GraphicGroup` kiểm tra điều này khi thêm con để bảo đảm toàn bộ cây dùng chung backend.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class BridgeCompositeExample {
    // Bridge: Implementor contract.
    interface Renderer {
        void beginGroup();
        void endGroup();
        void drawCircle(int radius);
        void drawRectangle(int width, int height);
    }

    // Concrete Implementor thứ nhất.
    static final class VectorRenderer implements Renderer {
        private int depth;

        private void indent() {
            for (int i = 0; i < depth; i++) {
                System.out.print("  ");
            }
        }

        public void beginGroup() {
            indent();
            System.out.println("vector group {");
            depth++;
        }

        public void endGroup() {
            depth--;
            indent();
            System.out.println("}");
        }

        public void drawCircle(int radius) {
            indent();
            System.out.println("vector circle radius=" + radius);
        }

        public void drawRectangle(int width, int height) {
            indent();
            System.out.println("vector rectangle " + width + "x" + height);
        }
    }

    // Concrete Implementor thứ hai.
    static final class RasterRenderer implements Renderer {
        private int depth;

        private void indent() {
            for (int i = 0; i < depth; i++) {
                System.out.print("  ");
            }
        }

        public void beginGroup() {
            indent();
            System.out.println("raster layer {");
            depth++;
        }

        public void endGroup() {
            depth--;
            indent();
            System.out.println("}");
        }

        public void drawCircle(int radius) {
            indent();
            System.out.println("rasterize circle radius=" + radius);
        }

        public void drawRectangle(int width, int height) {
            indent();
            System.out.println("rasterize rectangle " + width + "x" + height);
        }
    }

    // Composite Component và Bridge Abstraction.
    static abstract class Graphic {
        private final Renderer renderer;

        protected Graphic(Renderer renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        final Renderer renderer() {
            return renderer;
        }

        public abstract void draw();
    }

    // Composite Leaf và Refined Abstraction.
    static final class Circle extends Graphic {
        private final int radius;

        Circle(Renderer renderer, int radius) {
            super(renderer);
            if (radius <= 0) {
                throw new IllegalArgumentException(
                        "Radius must be positive");
            }
            this.radius = radius;
        }

        @Override
        public void draw() {
            renderer().drawCircle(radius);
        }
    }

    // Composite Leaf và Refined Abstraction.
    static final class Rectangle extends Graphic {
        private final int width;
        private final int height;

        Rectangle(Renderer renderer, int width, int height) {
            super(renderer);
            if (width <= 0 || height <= 0) {
                throw new IllegalArgumentException(
                        "Dimensions must be positive");
            }
            this.width = width;
            this.height = height;
        }

        @Override
        public void draw() {
            renderer().drawRectangle(width, height);
        }
    }

    // Composite Composite và Refined Abstraction.
    static final class GraphicGroup extends Graphic {
        private final List<Graphic> children = new ArrayList<>();

        GraphicGroup(Renderer renderer) {
            super(renderer);
        }

        public void add(Graphic child) {
            Objects.requireNonNull(child, "child");
            if (child == this) {
                throw new IllegalArgumentException(
                        "A group cannot contain itself");
            }
            if (child.renderer() != renderer()) {
                throw new IllegalArgumentException(
                        "All nodes in a tree must share one Renderer instance");
            }
            children.add(child);
        }

        public boolean remove(Graphic child) {
            return children.remove(child);
        }

        @Override
        public void draw() {
            renderer().beginGroup();
            try {
                for (Graphic child : children) {
                    child.draw();
                }
            } finally {
                renderer().endGroup();
            }
        }
    }

    // Composition root: chọn một backend cho toàn bộ cây.
    static Graphic createScene(Renderer renderer) {
        GraphicGroup root = new GraphicGroup(renderer);
        GraphicGroup header = new GraphicGroup(renderer);

        header.add(new Circle(renderer, 5));
        header.add(new Rectangle(renderer, 12, 4));

        root.add(header);
        root.add(new Circle(renderer, 3));
        root.add(new Rectangle(renderer, 20, 8));
        return root;
    }

    public static void main(String[] args) {
        Graphic vectorScene = createScene(new VectorRenderer());
        System.out.println("Render with vector backend:");
        vectorScene.draw();

        Graphic rasterScene = createScene(new RasterRenderer());
        System.out.println("Render with raster backend:");
        rasterScene.draw();
    }
}
```

Chạy ví dụ bằng Java 8 trở lên:

```bash
javac BridgeCompositeExample.java
java BridgeCompositeExample
```

`createScene` tạo cùng cấu trúc cây cho mọi backend. Khi truyền `VectorRenderer`, mọi node trong cây giữ cùng một instance vector. Khi truyền `RasterRenderer`, cấu trúc cây được tạo lại với cùng backend raster. `GraphicGroup` không cần biết backend cụ thể; nó chỉ duyệt các `Graphic` con. Các node lá ủy quyền thao tác vẽ qua `Renderer`.

## 6. Vì sao cần dùng cùng một backend instance?

Trong ví dụ, `GraphicGroup.add()` so sánh tham chiếu renderer của node con với renderer của nhóm. Điều này bảo đảm toàn bộ cây dùng cùng một đối tượng backend, không chỉ cùng loại lớp.

Lý do có thể quan trọng trong hệ thống thật:

- Renderer có thể giữ trạng thái phiên vẽ, tài nguyên hoặc bộ đệm dùng chung.
- `beginGroup()` và `endGroup()` cần tác động lên cùng một ngữ cảnh.
- Các node trong cùng cây cần dùng cùng cấu hình, độ phân giải, màu sắc hoặc thiết bị đích.
- Việc chuyển backend phải là quyết định nhất quán ở cấp toàn cây.

Nếu ứng dụng cho phép mỗi nhánh dùng một backend khác nhau, quy tắc kiểm tra identity có thể được nới lỏng. Tuy nhiên, khi đó phải xác định rõ cách xử lý nhóm cha, trạng thái vẽ và các phép biến đổi xuyên qua ranh giới backend. Không nên vô tình trộn nhiều renderer chỉ vì constructor nhận một interface.

## 7. Phân chia trách nhiệm giữa Bridge và Composite

| Trách nhiệm | Bridge đảm nhiệm | Composite đảm nhiệm |
|---|---|---|
| Tách loại hình khỏi backend vẽ | Có | Không |
| Định nghĩa hợp đồng renderer | Có, qua Implementor | Không |
| Thêm backend mới | Thêm Concrete Implementor | Không ảnh hưởng cấu trúc cây |
| Thêm loại node lá mới | Thêm Refined Abstraction và thao tác cần thiết trong contract | Node mới triển khai Component |
| Quản lý danh sách node con | Không | Có |
| Duyệt cấu trúc cây | Không phải trách nhiệm chính | Có |
| Cho Client gọi thống nhất trên node đơn và nhóm | Cung cấp API abstraction | Cung cấp Component chung cho Leaf và Composite |

Composite không quyết định cách vẽ; nó chỉ tổ chức và chuyển tiếp lời gọi. Bridge không quyết định node nào là con của node nào; nó chỉ kết nối abstraction với backend. Việc giữ ranh giới này giúp mỗi mẫu giải quyết đúng một lý do thay đổi.

## 8. Mở rộng độc lập hai chiều

Khi cấu trúc đã được tách, có thể mở rộng theo từng phía.

**Thêm backend mới:** tạo `SvgRenderer implements Renderer`. Backend mới hiện thực các thao tác vẽ và phạm vi nhóm. `Circle`, `Rectangle` và `GraphicGroup` không cần thêm lớp SVG riêng. Composition root chỉ cần truyền `SvgRenderer` vào `createScene`.

**Thêm loại node mới:** tạo `Triangle extends Graphic`, giữ dữ liệu hình tam giác và gọi một thao tác tương ứng trên `Renderer`. Nếu contract chưa có `drawTriangle`, việc bổ sung thao tác này là thay đổi hợp đồng Implementor và cần cập nhật tất cả backend hiện có. Một lựa chọn khác là dùng thao tác tổng quát như `drawPath(ShapeData)` nếu miền bài toán phù hợp và contract được thiết kế từ đầu cho nhiều hình.

**Thêm kiểu nhóm mới:** có thể tạo một Refined Abstraction khác vẫn triển khai `Graphic`, chẳng hạn `ClippedGroup` hoặc `TransformedGroup`. Nhóm mới tiếp tục dùng Composite để chứa con và Bridge để ủy quyền thao tác nền tảng cần thiết.

Điều quan trọng là mỗi chiều chỉ thay đổi những hợp đồng liên quan. Thêm backend không nên buộc sửa cây đối tượng; thêm node mới không nên tạo một lớp node riêng cho từng backend.

## 9. Chuyển backend và vòng đời cây

Vì mỗi `Graphic` trong ví dụ giữ `Renderer` bất biến (`final`), để đổi backend ta tạo lại cây với cùng dữ liệu nhưng renderer khác. Trong ứng dụng lớn, nên tách dữ liệu mô tả cảnh khỏi các đối tượng render:

1. Lưu cấu trúc scene hoặc model đồ họa độc lập với backend.
2. Composition root chọn `Renderer`.
3. Factory dựng cây `Graphic` từ model và truyền cùng renderer vào mọi node.
4. Client gọi `draw()` trên gốc cây.

Khi cần đổi backend, dựng lại cây từ model với renderer mới. Cách này giữ trạng thái nghiệp vụ của scene độc lập với tài nguyên riêng của backend. Nếu cần thay backend trên cùng cây đang sống, có thể thiết kế một `RendererHandle` dùng chung và cho phép thay delegate bên trong, nhưng cần quản lý đồng bộ và vòng đời tài nguyên rõ ràng.

## 10. Lỗi thường gặp khi kết hợp hai mẫu

**Tạo lớp cho từng cặp node/backend.** Các lớp như `VectorCircle`, `RasterCircle` hoặc `VectorGroup` làm hai chiều bị ghép cứng trở lại. Hãy giữ loại node trong abstraction và cách vẽ trong Implementor.

**Để Composite biết backend cụ thể.** Nếu `GraphicGroup` kiểm tra `instanceof VectorRenderer`, Composite đang phụ thuộc vào implementation. Nó chỉ nên gọi `Renderer` qua contract.

**Để backend quản lý cấu trúc cây.** Nếu `Renderer` chứa danh sách `Graphic` và quyết định node nào là con, hai trách nhiệm đã bị đảo lộn. Cây thuộc Composite; backend chỉ thực hiện thao tác render.

**Cho phép mỗi node dùng backend khác nhau ngoài ý muốn.** Khi backend giữ trạng thái phiên, cây có thể bị lệch ngữ cảnh. Hãy chọn backend ở composition root và bảo đảm các node dùng chung instance nếu yêu cầu là một backend cho toàn cây.

**Quên xử lý nhóm lồng nhau.** Composite cần bảo đảm mỗi lần bắt đầu nhóm đều có kết thúc tương ứng, kể cả khi một node con ném exception. Ví dụ dùng `try/finally` để gọi `endGroup()`.

**Không kiểm soát chu kỳ trong cây.** Một Composite có thể vô tình chứa chính nó hoặc chứa một tổ tiên, gây đệ quy vô hạn khi duyệt. Ví dụ đã chặn trường hợp trực tiếp `child == this`; triển khai sản phẩm cần kiểm tra cả chu kỳ gián tiếp nếu cấu trúc có thể bị thay đổi tùy ý.

**Đưa quá nhiều thao tác riêng vào Renderer.** Nếu mỗi loại node mới buộc thêm nhiều phương thức chỉ một backend hiểu, contract có thể đang quá phụ thuộc vào các lớp cụ thể. Hãy cân nhắc kiểu dữ liệu hình học chung hoặc capability interface phù hợp, đồng thời đánh giá tác động lên các backend hiện có.

## 11. Kiểm thử cấu trúc cây và backend

Nên kiểm thử hai chiều riêng và kiểm thử sự phối hợp giữa chúng.

| Loại kiểm thử | Điều cần xác nhận |
|---|---|
| Composite test | `GraphicGroup` gọi `draw()` cho tất cả node con và nhóm lồng nhau. |
| Bridge test | Mỗi loại node gọi đúng phương thức của `Renderer`. |
| Backend contract test | Mỗi Concrete Implementor tuân thủ ngữ nghĩa `beginGroup`, `endGroup` và thao tác vẽ. |
| Shared backend test | Thêm node dùng renderer khác bị từ chối khi cây yêu cầu một backend duy nhất. |
| Exception test | `endGroup()` vẫn được gọi khi một node con thất bại. |
| Integration test | Toàn cây được render đúng bằng từng backend được hỗ trợ. |

Một fake renderer có thể ghi lại chuỗi sự kiện để kiểm tra thứ tự:

```text
beginGroup
  beginGroup
    drawCircle(5)
    drawRectangle(12, 4)
  endGroup
  drawCircle(3)
  drawRectangle(20, 8)
endGroup
```

Test này xác nhận Composite duyệt cây đúng thứ tự và Bridge chuyển các thao tác qua cùng implementor. Kiểm thử trên backend thật vẫn cần thiết nếu renderer sử dụng driver, thư viện đồ họa hoặc tài nguyên ngoài.

## 12. Khi nào nên kết hợp Bridge và Composite?

Kết hợp hai mẫu có ích khi đồng thời có hai nhu cầu:

- Client cần làm việc thống nhất với đối tượng đơn lẻ và nhóm đối tượng theo cấu trúc cây.
- Các node trong cây cần hoạt động trên nhiều backend hoặc nền tảng triển khai khác nhau.

Ví dụ phù hợp gồm scene đồ họa nhiều backend, cấu trúc tài liệu được xuất qua nhiều định dạng, cây giao diện có renderer theo nền tảng hoặc cây lệnh được thực thi trên nhiều môi trường.

Không cần thêm Bridge nếu chỉ có một backend cố định và không dự kiến thay đổi. Không cần Composite nếu không có cấu trúc part-whole hoặc nhu cầu xử lý node đơn và nhóm thống nhất. Chỉ dùng cả hai khi hai lý do thiết kế thực sự hiện diện.

## 13. Checklist review

- `Graphic` cung cấp Component API chung và giữ Implementor qua composition.
- `Circle`, `Rectangle` và các node lá không phụ thuộc renderer cụ thể.
- `GraphicGroup` chỉ quản lý con và chuyển tiếp lời gọi theo Composite.
- `Renderer` định nghĩa contract nền tảng đủ rõ cho mọi backend.
- Concrete Implementor không biết cấu trúc cây hoặc Client.
- Composition root chọn một backend và truyền cùng instance vào toàn cây khi yêu cầu là backend chung.
- Không có lớp riêng cho từng cặp node/backend.
- Nhóm lồng nhau luôn đóng phạm vi đúng, kể cả khi có exception.
- Kiểm thử riêng từng mẫu và kiểm thử tích hợp trên toàn cây.

## Kết luận

Composite tổ chức các đối tượng thành cây và cho Client xử lý node đơn hoặc nhóm qua cùng Component API. Bridge tách các node abstraction khỏi backend triển khai qua Implementor contract. Khi kết hợp, mỗi node trong cây có thể dùng cùng một renderer được chọn tại composition root; Composite quản lý cấu trúc và duyệt cây, còn Bridge ủy quyền thao tác nền tảng. Thiết kế này cho phép mở rộng loại node và backend độc lập mà không phải tạo lớp cho từng tổ hợp.
