# Chạy các tổ hợp bằng mã client dùng chung API abstraction

Một cách kiểm tra thiết kế Bridge trong Java là viết một đoạn client chỉ nhận kiểu abstraction, sau đó chạy đoạn mã đó với nhiều tổ hợp abstraction và implementation khác nhau. Nếu client có thể thực hiện cùng một kịch bản mà không cần biết lớp điều khiển cụ thể hay thiết bị cụ thể, hai chiều biến thể đã được nối qua một hợp đồng ổn định.

Trong module **SOFTWARE_DESIGN_DESIGN_PATTERN_STRUCTURAL_BRIDGE**, abstraction mô tả hành vi ở mức cao và giữ một tham chiếu đến implementor bằng composition. Refined abstraction mở rộng chức năng nghiệp vụ; concrete implementor thực hiện thao tác theo nền tảng hoặc thiết bị. Bài học này tập trung vào cách lắp ráp và chạy các tổ hợp đó bằng Java, cũng như cách giữ mã client dùng API chung.

## Mục tiêu của ví dụ

Xây dựng một hệ thống điều khiển có hai chiều biến thể:

- **Loại điều khiển:** điều khiển cơ bản và điều khiển nâng cao.
- **Thiết bị:** TV và loa Bluetooth.

Mỗi loại điều khiển có thể kết hợp với mỗi thiết bị. Nếu dùng kế thừa để tạo lớp cho từng tổ hợp, ta có thể phải tạo **DieuKhienCoBanTivi**, **DieuKhienCoBanLoa**, **DieuKhienNangCaoTivi**, **DieuKhienNangCaoLoa** và tiếp tục tạo lớp mới khi có thêm thiết bị hoặc loại điều khiển.

Với Bridge, ta xây dựng hai hệ phân cấp riêng:

| Chiều | Abstraction / Implementor | Các biến thể |
|---|---|---|
| Điều khiển | **DieuKhien** | **DieuKhienCoBan**, **DieuKhienNangCao** |
| Thiết bị | **ThietBi** | **Tivi**, **LoaBluetooth** |

Mã client dùng **DieuKhien** để thực hiện thao tác chung. Điểm lắp ráp đối tượng tạo các lớp cụ thể và truyền thiết bị vào constructor của điều khiển.

## Định nghĩa hợp đồng implementor

Interface **ThietBi** công bố những thao tác mà mọi thiết bị cần hỗ trợ:

~~~java
interface ThietBi {
    String tenThietBi();
    void bat();
    void tat();
    int layAmLuong();
    void datAmLuong(int muc);
}
~~~

Hợp đồng này giữ ngữ nghĩa chung cho TV và loa. Abstraction không cần biết thiết bị đang dùng thư viện nào hoặc lưu trạng thái ra sao.

## Cài đặt hai concrete implementor

TV và loa có thể có mức âm lượng ban đầu khác nhau, nhưng đều thực hiện cùng hợp đồng:

~~~java
final class Tivi implements ThietBi {
    private final String ten;
    private boolean dangBat;
    private int amLuong = 20;

    Tivi(String ten) {
        this.ten = ten;
    }

    @Override
    public String tenThietBi() {
        return ten;
    }

    @Override
    public void bat() {
        dangBat = true;
        System.out.println("TV [" + ten + "]: bật");
    }

    @Override
    public void tat() {
        dangBat = false;
        System.out.println("TV [" + ten + "]: tắt");
    }

    @Override
    public int layAmLuong() {
        return amLuong;
    }

    @Override
    public void datAmLuong(int muc) {
        amLuong = Math.max(0, Math.min(100, muc));
        System.out.println("TV [" + ten + "]: âm lượng = " + amLuong);
    }
}

final class LoaBluetooth implements ThietBi {
    private final String ten;
    private boolean dangBat;
    private int amLuong = 30;

    LoaBluetooth(String ten) {
        this.ten = ten;
    }

    @Override
    public String tenThietBi() {
        return ten;
    }

    @Override
    public void bat() {
        dangBat = true;
        System.out.println("Loa [" + ten + "]: bật");
    }

    @Override
    public void tat() {
        dangBat = false;
        System.out.println("Loa [" + ten + "]: tắt");
    }

    @Override
    public int layAmLuong() {
        return amLuong;
    }

    @Override
    public void datAmLuong(int muc) {
        amLuong = Math.max(0, Math.min(100, muc));
        System.out.println("Loa [" + ten + "]: âm lượng = " + amLuong);
    }
}
~~~

Hai lớp có trạng thái riêng và cách hiển thị riêng. Chúng không biết điều khiển cơ bản hay nâng cao đang sử dụng chúng.

## Xây dựng abstraction và refined abstraction

Lớp **DieuKhien** giữ tham chiếu **ThietBi**. Các thao tác chung được triển khai bằng cách ủy quyền qua interface:

~~~java
import java.util.Objects;

abstract class DieuKhien {
    private final ThietBi thietBi;

    protected DieuKhien(ThietBi thietBi) {
        this.thietBi = Objects.requireNonNull(thietBi);
    }

    public final void batThietBi() {
        thietBi.bat();
    }

    public final void tatThietBi() {
        thietBi.tat();
    }

    public final void tangAmLuong() {
        thietBi.datAmLuong(thietBi.layAmLuong() + 10);
    }

    public final String tenThietBi() {
        return thietBi.tenThietBi();
    }

    public abstract String tenDieuKhien();

    protected final ThietBi thietBi() {
        return thietBi;
    }
}
~~~

**DieuKhienCoBan** sử dụng các thao tác chung. **DieuKhienNangCao** bổ sung chức năng tắt tiếng:

~~~java
final class DieuKhienCoBan extends DieuKhien {
    DieuKhienCoBan(ThietBi thietBi) {
        super(thietBi);
    }

    @Override
    public String tenDieuKhien() {
        return "Cơ bản";
    }
}

final class DieuKhienNangCao extends DieuKhien {
    DieuKhienNangCao(ThietBi thietBi) {
        super(thietBi);
    }

    @Override
    public String tenDieuKhien() {
        return "Nâng cao";
    }

    public void tatTieng() {
        thietBi().datAmLuong(0);
    }
}
~~~

Phần quan trọng nằm ở trường **private final ThietBi thietBi**. Mỗi đối tượng điều khiển được ghép với một thiết bị khi khởi tạo. Các phương thức chung chỉ gọi interface; Java chọn phương thức của **Tivi** hoặc **LoaBluetooth** theo đối tượng runtime.

## Lắp ráp các tổ hợp tại composition root

Composition root là nơi tạo các đối tượng cụ thể và kết nối chúng. Có thể đặt trách nhiệm này trong một phương thức riêng:

~~~java
import java.util.List;

final class CauHinhUngDung {
    private CauHinhUngDung() {
    }

    static List<DieuKhien> taoCacToHop() {
        return List.of(
                new DieuKhienCoBan(new Tivi("TV phòng khách")),
                new DieuKhienCoBan(new LoaBluetooth("Loa phòng ngủ")),
                new DieuKhienNangCao(new Tivi("TV phòng họp")),
                new DieuKhienNangCao(new LoaBluetooth("Loa sân vườn"))
        );
    }
}
~~~

Mỗi phần tử trong danh sách có kiểu khai báo **DieuKhien**, nhưng đối tượng thực tế có thể là **DieuKhienCoBan** hoặc **DieuKhienNangCao**. Bên trong mỗi điều khiển, tham chiếu **ThietBi** trỏ đến TV hoặc loa tương ứng.

## Viết client chỉ phụ thuộc API abstraction chung

Phương thức sau nhận một **DieuKhien**, không nhận **Tivi**, **LoaBluetooth** hay một lớp điều khiển cụ thể:

~~~java
static void chayKichBan(String ten, DieuKhien dieuKhien) {
    System.out.println();
    System.out.println("-- " + ten + " --");
    System.out.println(
            "Điều khiển: " + dieuKhien.tenDieuKhien()
            + " | Thiết bị: " + dieuKhien.tenThietBi());

    dieuKhien.batThietBi();
    dieuKhien.tangAmLuong();
    dieuKhien.tatThietBi();
}
~~~

Client chỉ biết các thao tác chung của abstraction. Nó không cần:

- Kiểm tra đối tượng bằng **instanceof**.
- Ép kiểu sang **DieuKhienCoBan** hoặc **DieuKhienNangCao**.
- Tạo trực tiếp **Tivi** hoặc **LoaBluetooth**.
- Viết nhánh riêng cho từng tổ hợp điều khiển và thiết bị.

Đây là dấu hiệu quan trọng cho thấy hai chiều biến thể được tách đúng: client gọi một API ổn định, còn composition root chịu trách nhiệm chọn tổ hợp.

## Chạy toàn bộ tổ hợp bằng cùng một client

File chạy chính có thể dùng danh sách **DieuKhien** để chạy cùng kịch bản trên mọi tổ hợp:

~~~java
public class BridgeJavaDemo {
    public static void main(String[] args) {
        List<DieuKhien> cacToHop = CauHinhUngDung.taoCacToHop();

        int stt = 1;
        for (DieuKhien dieuKhien : cacToHop) {
            chayKichBan("Tổ hợp " + stt, dieuKhien);
            stt++;
        }

        DieuKhienNangCao dieuKhienNangCao =
                new DieuKhienNangCao(new Tivi("TV demo"));
        chayTinhNangNangCao(dieuKhienNangCao);
    }

    private static void chayKichBan(
            String ten, DieuKhien dieuKhien) {
        System.out.println();
        System.out.println("-- " + ten + " --");
        System.out.println(
                "Điều khiển: " + dieuKhien.tenDieuKhien()
                + " | Thiết bị: " + dieuKhien.tenThietBi());

        dieuKhien.batThietBi();
        dieuKhien.tangAmLuong();
        dieuKhien.tatThietBi();
    }

    private static void chayTinhNangNangCao(
            DieuKhienNangCao dieuKhien) {
        System.out.println();
        System.out.println("-- Tính năng riêng của điều khiển nâng cao --");
        dieuKhien.batThietBi();
        dieuKhien.tatTieng();
        dieuKhien.tatThietBi();
    }
}
~~~

Để biên dịch được thành một file Java độc lập, đặt các khai báo **ThietBi**, **Tivi**, **LoaBluetooth**, **DieuKhien**, hai lớp điều khiển và **CauHinhUngDung** ở cùng file **BridgeJavaDemo.java**. Chỉ lớp **BridgeJavaDemo** là public; các kiểu còn lại có thể để package-private như ví dụ. Đặt hai import **java.util.List** và **java.util.Objects** ở đầu file, mỗi import chỉ khai báo một lần.

## Kết quả chạy dự kiến

Với mức âm lượng khởi đầu là 20 cho TV và 30 cho loa, kịch bản chung tăng âm lượng thêm 10:

~~~text
-- Tổ hợp 1 --
Điều khiển: Cơ bản | Thiết bị: TV phòng khách
TV [TV phòng khách]: bật
TV [TV phòng khách]: âm lượng = 30
TV [TV phòng khách]: tắt

-- Tổ hợp 2 --
Điều khiển: Cơ bản | Thiết bị: Loa phòng ngủ
Loa [Loa phòng ngủ]: bật
Loa [Loa phòng ngủ]: âm lượng = 40
Loa [Loa phòng ngủ]: tắt

-- Tổ hợp 3 --
Điều khiển: Nâng cao | Thiết bị: TV phòng họp
TV [TV phòng họp]: bật
TV [TV phòng họp]: âm lượng = 30
TV [TV phòng họp]: tắt

-- Tổ hợp 4 --
Điều khiển: Nâng cao | Thiết bị: Loa sân vườn
Loa [Loa sân vườn]: bật
Loa [Loa sân vườn]: âm lượng = 40
Loa [Loa sân vườn]: tắt

-- Tính năng riêng của điều khiển nâng cao --
TV [TV demo]: bật
TV [TV demo]: âm lượng = 0
TV [TV demo]: tắt
~~~

Kết quả cho thấy cùng một phương thức **chayKichBan** hoạt động với cả bốn tổ hợp. Phần thân client không thay đổi khi đối tượng thực tế thay đổi; lời gọi được chuyển tiếp đến concrete implementor tương ứng.

## Khi client cần một tính năng riêng của refined abstraction

API chung chỉ nên chứa các hành vi mà mọi refined abstraction đều hỗ trợ. Trong ví dụ, **tatTieng()** chỉ có trên **DieuKhienNangCao**, vì vậy phương thức **chayTinhNangNangCao** nhận đúng kiểu đó.

Không nên ép kiểu một biến **DieuKhien** sang **DieuKhienNangCao** mà không kiểm tra hợp đồng. Nếu client thực sự cần tính năng tắt tiếng trên mọi điều khiển, hãy đưa hành vi đó vào API chung và bảo đảm mọi refined abstraction có thể thực hiện đúng ngữ nghĩa. Nếu đó là một capability tùy chọn, có thể mô hình hóa capability bằng interface riêng và để nơi lắp ráp cung cấp đối tượng phù hợp.

Phân biệt hai trường hợp:

- **Kịch bản chung:** nhận **DieuKhien**, chỉ gọi các thao tác được mọi loại điều khiển hỗ trợ.
- **Kịch bản chuyên biệt:** nhận **DieuKhienNangCao** hoặc một interface capability cụ thể, vì yêu cầu thực sự cần chức năng riêng.

Điều này giúp API chung không bị phình to bởi các thao tác chỉ một vài biến thể hỗ trợ.

## Thêm một biến thể mà không sửa client chung

Giả sử cần bổ sung máy chiếu. Ta tạo **MayChieu implements ThietBi** và cung cấp cách bật, tắt, đọc âm lượng, đặt âm lượng theo quy tắc của máy chiếu. Sau đó composition root ghép nó với điều khiển có sẵn:

~~~java
DieuKhien dieuKhienMayChieu =
        new DieuKhienCoBan(new MayChieu("Máy chiếu phòng đào tạo"));
~~~

Nếu **MayChieu** tuân thủ hợp đồng **ThietBi**, phương thức **chayKichBan(String, DieuKhien)** có thể chạy đối tượng mới ngay mà không cần sửa. Tương tự, thêm **DieuKhienHenGio extends DieuKhien** sẽ tạo thêm một refined abstraction có thể kết hợp với TV, loa hoặc máy chiếu.

Điều cần thay đổi nằm ở lớp mới và nơi lắp ráp tổ hợp. Client chung tiếp tục phụ thuộc vào abstraction. Nếu việc tạo đối tượng đến từ cấu hình, factory hoặc dependency injection container có thể đảm nhiệm composition root.

## Kiểm tra mã client có thực sự dùng API chung không

Khi review, hãy tìm các dấu hiệu sau:

| Kiểm tra | Thiết kế mong muốn | Dấu hiệu cần xem lại |
|---|---|---|
| Kiểu tham số của client | **DieuKhien** | Tham số nhận **Tivi** hoặc từng lớp điều khiển cụ thể dù chỉ cần hành vi chung. |
| Cách gọi thao tác | **dieuKhien.batThietBi()** | Gọi trực tiếp **thietBi.bat()** từ client. |
| Phân nhánh theo loại | Không cần nhánh cho các tổ hợp phổ biến. | Nhiều **instanceof** hoặc **switch** theo lớp điều khiển/thiết bị trong logic nghiệp vụ. |
| Nơi tạo concrete object | Composition root hoặc factory. | Concrete class được khởi tạo rải rác trong các phương thức nghiệp vụ. |
| Thêm biến thể | Thêm lớp và đăng ký tổ hợp. | Phải sửa mọi phương thức client để xử lý lớp mới. |

Một vài dòng khởi tạo concrete object trong composition root là bình thường. Mục tiêu không phải xóa mọi tham chiếu đến lớp cụ thể khỏi toàn bộ chương trình; mục tiêu là giới hạn kiến thức về lớp cụ thể ở nơi chịu trách nhiệm lắp ráp.

## Các bước biên dịch và chạy

Với JDK 9 trở lên để sử dụng **List.of**, có thể biên dịch và chạy từ thư mục chứa file:

~~~bash
javac BridgeJavaDemo.java
java BridgeJavaDemo
~~~

Nếu dự án dùng package, đặt file đúng thư mục package và chạy lệnh từ source root hoặc dùng cấu hình build của dự án. Nếu tách mỗi lớp thành file riêng, giữ các import ở đầu file tương ứng và bảo đảm tên file khớp với lớp public.

Ví dụ này dùng console output để nhìn thấy lời gọi được ủy quyền. Khi chuyển sang ứng dụng thật, có thể thay các concrete implementor bằng thiết bị phần cứng hoặc SDK, còn client chung vẫn gọi API abstraction.

## Checklist hoàn thành triển khai

Trước khi xem một triển khai Bridge là hoàn tất, hãy xác nhận:

1. Có ít nhất hai chiều biến thể với trách nhiệm và lý do thay đổi riêng.
2. Abstraction giữ interface implementor qua composition.
3. Các thao tác chung được cung cấp qua API abstraction ổn định.
4. Concrete implementor tuân thủ cùng ngữ nghĩa của interface.
5. Composition root chịu trách nhiệm tạo và ghép các đối tượng cụ thể.
6. Một phương thức client nhận abstraction có thể chạy với nhiều tổ hợp mà không cần kiểm tra kiểu concrete.
7. Tính năng chỉ thuộc refined abstraction được gọi qua API chuyên biệt hoặc capability được xác định rõ.
8. Có thể thêm một biến thể mới mà không phải sửa logic của client chung.

Khi các điều kiện này được đáp ứng, mã Java thể hiện rõ lợi ích của Bridge: các chiều biến thể được kết hợp bằng composition, còn client tiếp tục làm việc qua API abstraction chung.
