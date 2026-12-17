# Lưu phiên bản, chính sách lập hóa đơn và bằng chứng nhận từng phần khi so Odoo với ERPNext

## 1. Mục tiêu và phạm vi lab

Đây là bài thực hành thuộc chương **Lab và đối chứng** của dịch vụ **ERP_IMPLEMENTATION**: lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (fit-gap) đến cấu hình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, chuyển đổi hệ thống, nghiệm thu và hỗ trợ vận hành.

Khi so sánh **Odoo** với **ERPNext**, một ảnh chụp cho thấy “đã nhận hàng” không đủ để kết luận hai hệ thống đáp ứng cùng quy tắc mua hàng – công nợ. Cần biết **phiên bản cụ thể**, **chính sách cho phép lập hóa đơn**, **chứng từ nào đã được ghi nhận**, **mốc thời gian** và **số lượng được phép tính tiền khi mới nhận một phần đơn mua**.

Sau lab, người học cần:

1. Lập được hồ sơ môi trường và phiên bản có thể tái hiện cho từng nền tảng.
2. Thiết lập hoặc kiểm chứng yêu cầu **chỉ lập hóa đơn theo lượng thực nhận đã được chấp nhận**, không tự suy ra chính sách mặc định của nhà cung cấp.
3. Sử dụng cùng dữ kiện **TM-08, PO-08, HH-08, GR-81** để kiểm tra lượng đặt 100, nhận 60, còn chờ nhận 40, và giá trị đủ điều kiện hóa đơn **6.000.000 VND**.
4. Phân biệt lượng **còn phải nhận**, lượng **có thể lập hóa đơn tại thời điểm quan sát** và lượng **đã lập hóa đơn**.
5. Thu thập bằng chứng cùng định dạng để so sánh Odoo và ERPNext; kết luận rõ phần **đã chạy thử**, **chỉ đọc tài liệu** và **chưa xác minh**.

**Điểm dừng bắt buộc của bài:** ngay sau lần nhận **GR-81 ngày 04/06/2026**, trước khi ghi nhận IV-81. Các bước với GR-82 và IV-82 chỉ dùng làm kiểm tra nối tiếp nếu muốn xác nhận rằng 40 chiếc còn lại được xử lý đúng. Các nhánh thuế, thanh toán ngân hàng, giao dịch nội bộ, vốn lưu động, bán hàng và vận tải trong bộ dữ liệu TM-08 không được cộng vào số liệu của bài này.

## 2. Bộ dữ kiện chung: tình huống TM-08

Để đối chứng công bằng, hai môi trường thử nghiệm phải sử dụng **cùng dữ kiện và cùng giả định nghiệp vụ**. Đây là dữ liệu học tập; không sử dụng tài khoản ngân hàng hoặc thông tin của đối tác thật.

| Thuộc tính | Giá trị cố định của ca |
|---|---|
| Mã tình huống | **TM-08 · Từ đơn mua đến khóa sổ công ty thương mại**; nhánh thử so sánh mua hàng. |
| Doanh nghiệp, kho | **TM01**, kho **K01**. |
| Kỳ, múi giờ | Tháng **06/2026**, giờ Việt Nam; chốt sổ chung lúc **23:59 ngày 30/06/2026**. |
| Nhà cung cấp | **NCC-08**; trong hồ sơ nguồn có mã đăng ký mẫu **DK08**, tài khoản thử **TK08**; quyền bán **HH-08** cho tổ chức mua **M01** đến **30/06/2026**. |
| Mặt hàng | **HH-08**, đơn vị tính **chiếc**; hàng nhận trong ca đều đạt chất lượng. |
| Đơn đề nghị | **PR-08**, duyệt ngày **01/06/2026** cho 100 chiếc. |
| Đơn mua | **PO-08**, đặt ngày **02/06/2026**, số lượng **100 chiếc** × **100.000 VND/chiếc** = **10.000.000 VND**. |
| Lịch giao đã đặt | Lần 1: **04/06**; lần 2: **06/06**. |
| Lần nhận đầu | **GR-81**, ngày **04/06**: nhận **60 chiếc** HH-08, lô **L8**, kiện **HU-81**, vị trí **A01** trong K01. |
| Hóa đơn đợt 1 | **IV-81**, giá trị **6.000.000 VND**, được chấp nhận ngày **04/06** sau khi chứng minh GR-81. |
| Lần nhận sau | **GR-82**, ngày **07/06**: nhận **40 chiếc** cùng lô **L8**, kiện **HU-82**, vị trí **A02**. |
| Hóa đơn đợt 2 | **IV-82**, giá trị **4.000.000 VND**, được chấp nhận sau GR-82. |
| Quy ước tài chính | **VND**; tiền thuế, chiết khấu và chênh lệch tỷ giá trong ca chính đều **bằng 0**. |

Ngày **05/06**, có trạng thái **HOLD-08** tạm đình chỉ **đặt mua mới** với NCC-08 do yêu cầu đổi tài khoản. Đơn PO-08 còn 40 chiếc chưa giao vẫn tồn tại; trưởng mua phê duyệt tiếp tục nhận phần hàng của **đơn cũ** ngày 07/06, không mở quyền đặt đơn mới. Khóa thanh toán của kế toán được kiểm soát độc lập và chỉ giải quyết sau xác minh ngày 16/06. **Lab chính tại GR-81 ngày 04/06 xảy ra trước HOLD-08**, nên không viện dẫn khóa ngày 05/06 để bác bỏ hóa đơn ngày 04/06.

Trong TM-08 còn có hóa đơn cước mua **IN-08** trị giá 1.000.000 VND ngày **15/06** và phân bổ cho 100 chiếc. Khoản này **không thuộc giá đơn PO-08 và không dùng để tính giá trị được phép lập hóa đơn cho HH-08 tại GR-81**. Không đưa thêm cước giao khách, doanh thu bán, thu tiền hoặc thuế giả lập vào phép so này.

### 2.1. Kết quả số học cần dùng chung

\[
\begin{aligned}
\text{Giá trị PO-08} &=100\times100.000=10.000.000\;\text{VND}\\
\text{Đã nhận tại GR-81} &=60\;\text{chiếc}\\
\text{Còn phải nhận} &=100-60=40\;\text{chiếc}\\
\text{Đủ điều kiện hóa đơn tại GR-81} &=60\times100.000=6.000.000\;\text{VND}\\
\text{Giá trị của 40 chiếc chưa nhận} &=40\times100.000=4.000.000\;\text{VND}
\end{aligned}
\]

Chính sách cần kiểm chứng là: **chỉ hóa đơn hóa số lượng đã nhận hợp lệ**, với dung sai số lượng bằng **0** trong phép thử chặn vượt lượng. Tình trạng “đủ điều kiện lập hóa đơn” ở bước này **không đồng nghĩa với đã có hóa đơn được ghi sổ hoặc đã thanh toán**.

## 3. Trước khi thử: đóng băng phiên bản và điều kiện so sánh

Chức năng và tên trường của Odoo hoặc ERPNext có thể khác theo phiên bản, bản phân phối, ứng dụng cài đặt và tùy chỉnh. Một kết luận có thể đúng với bản cấu hình đang chạy nhưng không tự áp dụng cho mọi phiên bản. Vì thế, **phải ghi phiên bản trước khi làm thao tác đầu tiên**.

### 3.1. Nhật ký môi trường bắt buộc

| Trường nhật ký | Odoo | ERPNext |
|---|---|---|
| Môi trường thử và ID bài chạy | Điền URL/ID môi trường thử; không ghi mật khẩu. | Điền URL/ID môi trường thử; không ghi mật khẩu. |
| Phiên bản ứng dụng và build | Ghi số phiên bản, edition, build/commit nếu có. | Ghi phiên bản ERPNext và Frappe, build/commit nếu có. |
| Ngày giờ đo và múi giờ | Ghi thời gian thử ở Asia/Ho_Chi_Minh. | Ghi cùng quy ước thời gian. |
| Phân hệ cài đặt/đã bật | Mua hàng, tồn kho, kế toán và các phần liên quan thực dùng. | Buying, Stock, Accounts và các ứng dụng/tùy chỉnh liên quan. |
| Công ty, kho, tiền tệ | TM01, K01, VND; ghi mapping mã nếu hệ thống yêu cầu. | Cùng dữ kiện; ghi mapping mã nếu cần. |
| Chính sách nhận và lập hóa đơn | Tên lựa chọn thực tế, cấp áp dụng và bằng chứng cấu hình. | Tên thiết lập/quy trình chứng từ thực tế, mức cưỡng chế và bằng chứng. |
| Sản phẩm và đơn vị tính | HH-08, chiếc, giá 100.000; loại sản phẩm và chính sách liên quan. | HH-08, chiếc, giá 100.000; loại hàng và chính sách liên quan. |
| Quyền người dùng | Vai trò tạo PO, xác nhận nhận hàng, lập/duyệt hóa đơn. | Cùng các vai trò nghiệp vụ; ghi quyền thực tế. |
| Tùy chỉnh/ứng dụng bổ sung | Có/không và phiên bản tùy chỉnh; nêu nếu chúng ảnh hưởng chính sách. | Có/không và phiên bản tùy chỉnh; nêu nếu chúng ảnh hưởng chính sách. |
| Tình trạng kiểm thử | **Chưa chạy** trước khi bắt đầu; cập nhật sau mỗi bước. | **Chưa chạy** trước khi bắt đầu; cập nhật sau mỗi bước. |

Không điền giả một phiên bản “mẫu” vào cột kết quả và gọi là bằng chứng. Ảnh chụp **About/System Information**, thông tin ứng dụng thực tế và trang thiết lập cần nằm trong gói minh chứng. Nếu người học chỉ có tài liệu sản phẩm mà chưa có môi trường chạy, ghi **“Chỉ đọc tài liệu”**, nguồn, phiên bản tài liệu và điểm cần xác minh; không gắn **PASS**.

### 3.2. Làm cho hai môi trường có cùng điều kiện

1. Dùng **môi trường thử cô lập**, tạo TM01, K01, HH-08, NCC-08; xác nhận tổ chức mua **M01** và quyền giao dịch NCC-08 trong phạm vi được duyệt, đơn vị tính là chiếc. Nếu ERP dùng tên/mã nội bộ khác, ghi cột ánh xạ về cùng ID TM-08.
2. Giá **100.000 VND/chiếc**, thuế và chiết khấu bằng 0. Không nhập cước mua 15/06 hoặc giao dịch bán vào checkpoint GR-81.
3. Khởi tạo trạng thái **không có nhận hàng và không có hóa đơn** cho PO-08 ở đầu phép thử; xác nhận không có bản ghi từ lần chạy trước.
4. Thống nhất **định nghĩa nhận hợp lệ**: chứng từ đã được xác nhận/hoàn tất theo cơ chế của từng sản phẩm, gắn với PO-08, số lượng 60, không chỉ có bản nháp.
5. Thống nhất **định nghĩa hóa đơn được ghi nhận**: trạng thái đã duyệt/ghi sổ theo thiết kế thử và chứng từ có tham chiếu đơn mua hoặc chứng từ nhận; hóa đơn nháp chưa ghi sổ không được cộng như công nợ thực tế.
6. Giữ bản chụp/snapshot có thể khôi phục trước từng nhánh âm tính để không làm thay đổi ca chuẩn; ghi người thực hiện và giờ thao tác.

**Cẩn trọng về dữ liệu ngày:** ngày chứng từ theo ca là 02/06, 04/06, 07/06/2026. Nếu môi trường chặn ghi lùi kỳ hoặc khóa sổ, người phụ trách phải lập kỳ thử riêng và ghi rõ ngày hệ thống thực thi, ngày chứng từ, cùng ảnh hưởng đến kết quả. Không âm thầm chuyển ngày rồi so hai nền tảng như thể cùng mốc.

## 4. Khái niệm cần đối chứng ở cả hai sản phẩm

| Khái niệm kinh doanh | Odoo – đối tượng cần tìm/ghi lại | ERPNext – đối tượng cần tìm/ghi lại | Điều phải chứng minh |
|---|---|---|---|
| Yêu cầu mua PR-08 | Yêu cầu hoặc quy trình phê duyệt mua thực dùng; ghi nếu là tùy chỉnh. | Quy trình yêu cầu vật tư/mua phù hợp; ghi nếu là tùy chỉnh. | PR-08 được duyệt ngày 01/06 và dẫn tới PO-08; không mặc định hai hệ thống cùng tên chứng từ PR. |
| Đơn đặt hàng PO-08 | **Purchase Order** cùng dòng sản phẩm và giá. | **Purchase Order** cùng dòng sản phẩm và giá. | 100 chiếc, 10.000.000 VND; theo dõi phần giao còn mở. |
| Biên nhận GR-81 | Chứng từ **Receipt/stock picking** gắn PO và chuyển kho đã hoàn tất. | **Purchase Receipt** đã xác nhận, gắn PO. | 60 chiếc vào K01; truy vết được mã lô/kiện/vị trí theo cấu hình và phạm vi hỗ trợ. |
| Hóa đơn mua IV-81 | **Vendor Bill** gắn PO hoặc quá trình nhận theo chức năng bản đang chạy. | **Purchase Invoice** gắn PO và/hoặc Purchase Receipt. | Tối đa 60 chiếc đủ điều kiện, 6.000.000 VND, không có hóa đơn kép. |
| Hàng chưa nhận | Lượng còn phải giao/nhận trên PO hoặc giao dịch kho liên quan. | Lượng còn nhận trên PO và chứng từ nhận liên quan. | **40 chiếc** vẫn mở ở PO-08 sau GR-81. |
| Quy tắc “theo hàng đã nhận” | Kiểm tra chính sách kiểm soát lượng lập hóa đơn của sản phẩm/đơn mua; nhiều bản có lựa chọn theo lượng nhận. | Kiểm tra quy trình Purchase Invoice lấy hàng từ Purchase Receipt, thiết lập yêu cầu phải có receipt và kiểm soát vượt lượng nếu có. | **Hành vi thực nghiệm** chặn ghi hóa đơn quá 60 là tiêu chí; không coi tên trường hay mặc định là bằng chứng tương đương. |

Ở Odoo, người thử cần ghi **tên điều khiển chính sách thực tế** (trong nhiều phiên bản được mô tả là *Control Policy / On received quantities*). Ở ERPNext, cần ghi chính xác **cách tạo hóa đơn từ Purchase Receipt** và các **Buying/Accounts Settings, validation hoặc tùy chỉnh** đang quyết định có chặn lượng chưa nhận hay không. Không suy luận rằng hai sản phẩm có cùng một công tắc hay mặc định thực thi cùng quy tắc.

Nếu chứng từ ERPNext vẫn cho phép ghi hóa đơn 100 chiếc khi chỉ nhận 60, kết luận đúng là **cấu hình/luồng hiện tại chưa đáp ứng tiêu chí kiểm soát của lab**. Cần kiểm tra phương án chuẩn, quy tắc phê duyệt hoặc cấu hình hợp lệ trước khi đề xuất tùy chỉnh; không tự báo “ERPNext không làm được” từ một lần chạy hoặc từ tài liệu của bản khác. Cùng nguyên tắc được áp dụng cho Odoo.

## 5. Thực hành A — Odoo tại điểm dừng GR-81

### 5.1. Chuẩn bị cấu hình và dữ liệu

1. Tạo hoặc kiểm tra công ty **TM01**, kho **K01**, hàng tồn kho **HH-08** tính bằng chiếc, nhà cung cấp **NCC-08**, tiền tệ VND; lưu chứng cứ loại sản phẩm, đơn vị tính, giá mua và quyền cần dùng.
2. Trong các thiết lập mua hàng/sản phẩm thực tế của phiên bản đang chạy, tìm và ghi **chính sách kiểm soát hóa đơn dựa trên lượng đã nhận**. Nếu có lựa chọn theo lượng đặt và theo lượng nhận, chọn **theo lượng nhận**; chụp cấu hình cùng phiên bản. Nếu không có đúng tên hoặc chức năng, ghi cách hệ thống kiểm soát tương ứng và đánh dấu điều chưa xác minh.
3. Lập **PO-08 ngày 02/06/2026**, số lượng 100, giá 100.000, tổng 10.000.000; xác nhận PO theo vai trò hợp lệ. Chụp trạng thái PO trước nhận với thông tin số lượng và hồ sơ liên kết.

### 5.2. Dừng tại nhận từng phần

4. Tại chứng từ nhận liên quan PO-08, ghi thực nhận **60 chiếc** vào K01 ngày **04/06/2026**, dùng mã đối chiếu **GR-81**, lô **L8**, kiện **HU-81**, vị trí **A01** nếu cấu hình kho hỗ trợ. Xác nhận hoàn tất **chỉ 60**, giữ **40** đang chờ; không làm hoàn tất 100 rồi điều chỉnh tay xuống 60 chỉ để tạo số đẹp.
5. Trở lại PO-08 và báo cáo kho, ghi bằng chứng: lượng đã nhận 60, còn nhận 40, lượng chấp nhận đủ điều kiện được hóa đơn **60** và giá trị **6.000.000 VND** trước khi có IV-81.
6. Khởi tạo **Vendor Bill IV-81** từ luồng cho phép của PO/receipt theo phiên bản; xác minh dòng hóa đơn đề xuất **60 chiếc × 100.000 = 6.000.000**. Nếu hệ thống đề xuất khác, không sửa âm thầm để lấy kết quả mong muốn; lưu ảnh và điều tra chính sách.
7. Sau khi đã ghi **checkpoint trước hóa đơn**, mới xác nhận/ghi sổ IV-81 theo quyền thử nghiệm. Xác minh được số tham chiếu PO-08, GR-81 nếu hệ thống có liên kết, số lượng 60, tiền chưa thanh toán 6.000.000; chụp lại lượng còn được hóa đơn **0** ở thời điểm sau IV-81 (cho tới khi nhận tiếp).

**Chú ý:** ở một số phiên bản Odoo, chứng từ nhận có thể tách *backorder* cho phần 40 chiếc. Hãy ghi cách hệ thống thể hiện backorder và đối chiếu với PO thay vì tự coi một nút hoặc trạng thái chung là bằng chứng PO đã đóng hoàn toàn.

## 6. Thực hành B — ERPNext với cùng PO-08 và GR-81

### 6.1. Chuẩn bị cấu hình và dữ liệu

1. Tạo hoặc kiểm tra **Company TM01, Warehouse K01, Item HH-08, Supplier NCC-08** và thiết lập mua hàng tồn kho phù hợp; ghi phiên bản **ERPNext và Frappe** cùng những tùy chỉnh có ảnh hưởng.
2. Kiểm tra trong Buying/Accounts Settings và quy trình chứng từ thực tế xem **Purchase Receipt có phải điều kiện trước Purchase Invoice** đối với hàng tồn kho của bài thử hay không. Ghi cả **cấu hình** và **kiểm chứng qua thao tác**, vì liên kết hóa đơn với receipt chưa mặc nhiên chứng minh mọi cách nhập hóa đơn đều bị chặn nếu không có kiểm soát bổ sung.
3. Lập **Purchase Order PO-08 ngày 02/06/2026**, 100 chiếc HH-08 × 100.000 VND, tổng 10.000.000; xác nhận/submit bằng người có quyền; đối chiếu số lượng chưa nhận 100.

### 6.2. Dừng tại nhận từng phần

4. Tạo **Purchase Receipt GR-81** tham chiếu PO-08, ghi **60 chiếc** ngày **04/06/2026**, vào K01. Lưu mã lô L8 và thông tin HU-81/A01 nếu mô hình kho của phiên bản hỗ trợ qua các trường/công cụ đang dùng; nếu phải dùng trường tùy chỉnh hoặc không có mô hình HU tương đương, **ghi rõ sự khác biệt**, không tuyên bố tương đương về quản lý kiện.
5. **Submit Purchase Receipt**. Mở PO và hồ sơ nhận để xác nhận **đã nhận 60, còn chờ nhận 40**. Chụp log hoặc màn hình số lượng ở thời điểm **chưa tạo hóa đơn**.
6. Tạo **Purchase Invoice** theo luồng lấy dòng từ **Purchase Receipt đã submit** và ghi tham chiếu **IV-81** của ca. Kiểm tra số lượng đề nghị 60, giá trị **6.000.000** và liên kết PO-08/GR-81. Nếu invoice được tạo trực tiếp từ PO và đề xuất 100 dù mới nhận 60, cần ghi thành phép thử khác về điểm kiểm soát, không sửa số và ghi **PASS** cho yêu cầu nhận-tới-hóa-đơn.
7. Submit/ghi nhận IV-81 theo vai trò thử nghiệm sau khi đã giữ bằng chứng checkpoint. Kiểm tra công nợ NCC-08 **6.000.000 VND chưa trả**, số lượng còn nhận **40**. Ghi rõ trạng thái giá trị chưa ghi hóa đơn dựa trên receipt tại thời điểm đó: **0**.

**Cần phân biệt hai loại bằng chứng:** (a) luồng thao tác dùng để tạo hóa đơn 60 từ GR-81 và (b) khả năng **ngăn** người dùng ghi hóa đơn 100 qua một đường khác. Nếu chỉ làm (a), chỉ xác nhận được **luồng tạo đúng**, chưa xác nhận chính sách chặn đã được thực thi trên toàn bộ đường nhập.

## 7. Bảng checkpoint bắt buộc và công thức đối soát

Hai nền tảng phải được chụp tại **cùng trạng thái nghiệp vụ**, không so Odoo đã ghi IV-81 với ERPNext còn ở chứng từ nhận chưa lập hóa đơn.

Giả sử đơn mua chỉ có một dòng hàng HH-08 và không có hàng trả nhà cung cấp, giảm giá hoặc thay đổi giá tại các checkpoint dưới đây:

\[
\begin{aligned}
Q_{\text{còn nhận}} &= Q_{\text{đặt}} - Q_{\text{đã nhận hợp lệ}}\\
Q_{\text{có thể lập hóa đơn ngay}} &= \max(0,Q_{\text{đã nhận hợp lệ}} - Q_{\text{đã hóa đơn hợp lệ}})\\
V_{\text{có thể lập hóa đơn ngay}} &= Q_{\text{có thể lập hóa đơn ngay}}\times100.000
\end{aligned}
\]

| Checkpoint | Đã đặt | Đã nhận hợp lệ | Còn phải nhận | Đã hóa đơn hợp lệ | Có thể hóa đơn **ngay** | Giá trị hóa đơn **ngay** |
|---|---:|---:|---:|---:|---:|---:|
| C0. PO-08 đã duyệt, chưa nhận | 100 | 0 | 100 | 0 | 0 | 0 |
| **C1. Sau GR-81, trước IV-81** | **100** | **60** | **40** | **0** | **60** | **6.000.000** |
| C2. Sau IV-81 hợp lệ | 100 | 60 | 40 | 60 | 0 | 0 |
| C3. Sau GR-82, trước IV-82 | 100 | 100 | 0 | 60 | 40 | 4.000.000 |
| C4. Sau IV-82 hợp lệ | 100 | 100 | 0 | 100 | 0 | 0 |

**C1 là bằng chứng trung tâm của bài.** Trước khi tạo hoặc ghi sổ IV-81, người học phải chứng minh cả **số nhận = 60**, **số còn nhận = 40** và **số đủ điều kiện lập hóa đơn = 60**. Một ảnh chỉ có PO 100 hoặc chỉ có invoice 6.000.000 không cho thấy chính sách theo hàng nhận đã thực sự được áp dụng.

Sau khi nhận đủ ở C3, giá trị hóa đơn của **40 chiếc còn lại là 4.000.000 VND**, không phải 10.000.000, vì 60 chiếc đã nằm trong IV-81. Cộng **hai hóa đơn hợp lệ IV-81 + IV-82 = 10.000.000 VND** bằng giá trị PO-08; không có thuế, cước hoặc chênh lệch tỷ giá ở phép tính này.

Mốc **IV-81 ngày 04/06** trong dữ liệu ca là hóa đơn đã chấp nhận nhưng **chưa thanh toán**. Đừng dùng nhãn “Paid” hoặc một bút toán ngân hàng để làm giả checkpoint; việc thanh toán thuộc hoạt động riêng trong tình huống TM-08 ngày 18/06.

## 8. Phép thử âm tính: chứng minh quy tắc chặn thật sự hoạt động

Các phép thử dưới đây **độc lập** và phải khôi phục lại bản chụp C1 trước mỗi phép thử. Chúng **không được cộng dồn** vào PO-08/GR-81 chuẩn. Thực hiện bằng người dùng nghiệp vụ phù hợp, tránh chỉ dùng quyền quản trị.

| Mã thử | Thao tác riêng | Kết quả nghiệp vụ cần đạt | Nếu không đạt, kết luận thế nào? |
|---|---|---|---|
| NEG-01 | Trước GR-81, thử lập/ghi hóa đơn mua 100 chiếc. | Không có 100 chiếc đủ điều kiện hóa đơn theo chính sách hàng đã nhận. | Ghi cách hệ thống cho phép/chặn và lỗ hổng điều kiện; không kết luận theo tài liệu. |
| **NEG-02** | Ở C1, nhập thử **61 chiếc** cho IV-81, giá **6.100.000**, dung sai số lượng **0**. | **Chặn ghi nhận 1 chiếc vượt**, tương đương **100.000 VND**; bản 61 chỉ còn nháp hoặc lỗi kiểm tra, không thành hóa đơn hợp lệ. | Kiểm tra chính sách, quyền và validation; ghi **FAIL/GAP** nếu bản ghi 61 được chấp nhận trái tiêu chí. |
| NEG-03 | Sau khi IV-81 60 chiếc đã ghi nhận, nhập lại cùng nhà cung cấp, số hóa đơn và giá trị 6.000.000. | Không tạo thêm hóa đơn mua hợp lệ bị trùng; có dấu vết cảnh báo/chặn theo thiết kế đã duyệt. | Nếu hệ thống chỉ cảnh báo hoặc cho ghi, ghi nhận đúng hành vi và đề xuất kiểm soát bổ sung. |
| NEG-04 | Lặp lại tác vụ hoàn tất GR-81 với cùng định danh chứng từ. | Không cộng thêm 60 chiếc vào tồn và lượng nhận của PO-08. | Đánh giá quy trình duyệt/chống trùng/chạy lại; lưu lỗi và báo cáo chênh lệch. |
| NEG-05 | Tại C2, thử lập thêm 40 chiếc trước GR-82. | Không còn lượng đã nhận chưa hóa đơn; **chặn** ghi thêm 4.000.000 cho tới khi GR-82 hợp lệ. | Phân biệt “còn mở trên PO” với “đủ điều kiện hóa đơn ngay”; báo GAP nếu hai khái niệm bị trộn. |

Trong phụ lục TM-08, nhánh thử riêng **IV-81 61 chiếc** vượt một chiếc so với 60 đã nhận và dung sai số lượng bằng 0. Chỉ chứng từ **60 chiếc đúng** mới được ghi; việc giữ bản 61 ở trạng thái nháp không làm tăng công nợ. Điều kiện chặn trùng cùng nhà cung cấp, số hóa đơn và giá trị là một **điểm kiểm soát riêng**, không thay thế việc kiểm tra lượng nhận.

Hãy báo cáo **kết quả thực tế** của mỗi phép thử, không gán sẵn PASS cho Odoo hoặc ERPNext. Phần mềm cho phép tạo **bản nháp** không nhất thiết là lỗi; điểm cần kiểm là **có thể ghi nhận thành hóa đơn hợp lệ khi chưa đủ hàng hay không** theo quy trình và quyền đã cấu hình.

## 9. Kiểm tra nối tiếp có kiểm soát: GR-82 và HOLD-08

Sau khi hoàn thành C1/C2 và lưu bằng chứng, có thể dùng đúng nhánh tiếp theo trong TM-08 để xác minh phần còn mở:

1. Ngày **05/06**, trạng thái **HOLD-08** chặn **đơn mua mới** với NCC-08. Đơn PO-08 còn mở **40 chiếc** và công nợ IV-81 **6.000.000 VND** không được tự hủy chỉ vì có hold.
2. Ngày **07/06**, trưởng mua phê duyệt tiếp nhận tiếp **PO-08 cũ**, không mở quyền đặt đơn mới. Sau đó xác nhận **GR-82 40 chiếc**, lô L8, kiện HU-82 tại A02. Đây là đợt giao chậm một ngày so với hạn 06/06.
3. Tại C3, đối chiếu PO-08 đã nhận **100/100**, còn phải nhận **0**; đã hóa đơn **60**, đủ điều kiện hóa đơn **40 chiếc = 4.000.000 VND**.
4. Ghi nhận IV-82 **4.000.000 VND** qua đúng luồng, không tạo lại IV-81. Tại C4, tổng hóa đơn mua 10.000.000, không có lượng nhận hay lượng hóa đơn mở còn lại.
5. Hệ thống chỉ có quyền mua hoặc quyền ghi hóa đơn phù hợp với phê duyệt thực tế. **Khóa thanh toán riêng** tồn tại cho đến khi kiểm soát viên xác minh qua đầu mối đã đăng ký ngày 16/06; không lấy việc đã nhận hàng làm căn cứ tự gỡ khóa thanh toán.

Phần này mở rộng kiểm thử về **trạng thái và phân quyền** nhưng không thay đổi mục tiêu của lab: bằng chứng chính vẫn là **lưu phiên bản + chính sách theo lượng nhận + checkpoint GR-81**. Nếu hai sản phẩm khác nhau về chức năng hold nhà cung cấp, ghi đó là một phát hiện riêng cần thiết kế hoặc kiểm soát tích hợp, không trộn vào kết luận về tính toán 60/40.

## 10. Hồ sơ bằng chứng bắt buộc: không chỉ có ảnh màn hình

Một lần chạy cần tạo một **gói bằng chứng có thể tái hiện**. Bằng chứng nên có tên thống nhất như **TM08-ODOO-C1-...** và **TM08-ERPNEXT-C1-...**; không dùng cùng một ảnh rồi gán cho hai môi trường. Không cần ghi mật khẩu hoặc thông tin ngân hàng thật.

| Mã | Bằng chứng cần có | Kiểm tra gì? |
|---|---|---|
| E-01 | Ảnh/trích xuất phiên bản và ứng dụng cài đặt, ngày giờ, người thử. | Đúng sản phẩm, edition/build, các phân hệ liên quan và môi trường. |
| E-02 | Ảnh/trích xuất chính sách lập hóa đơn, tính chất HH-08 và quyền người dùng. | Có điều kiện theo nhận thực tế; vị trí cấu hình, quyền được phép nhập và ghi. |
| E-03 | PO-08 đã xác nhận, trường lượng/đơn giá/giá trị, trạng thái trước nhận. | 100 × 100.000 = 10.000.000; NCC-08, TM01, K01. |
| **E-04** | **GR-81** đã hoàn tất, số lượng thực nhận, tham chiếu PO, ngày thực tế; báo cáo kho hoặc tồn. | 60 chiếc, còn phải nhận 40; lô L8, HU-81, A01 theo khả năng cấu hình. |
| **E-05** | **Màn hình/đầu ra tại C1 trước IV-81** thể hiện số lượng đủ điều kiện hóa đơn. | 60 chiếc; giá trị đủ điều kiện 6.000.000, không lấy từ một dòng đã sửa tay. |
| E-06 | IV-81 trước và sau phê duyệt, trạng thái và tham chiếu. | 60 chiếc, 6.000.000, không có hóa đơn trùng; công nợ chưa trả. |
| E-07 | Log lỗi/chặn của NEG-02 hoặc chứng cứ GAP nếu hệ thống vẫn cho submit 61. | Chặn vượt 1 chiếc = 100.000 theo dung sai 0. |
| E-08 | Nếu chạy nối tiếp: GR-82, IV-82, PO-08 sau cùng. | Nhận 100, hóa đơn tổng 10.000.000, còn mở 0. |

**Bằng chứng kiểm chứng** nên đồng thời có: ID chứng từ thực tế (có thể khác mã nhãn của ca), trạng thái đã duyệt/đã ghi, timestamp và múi giờ, tham chiếu cha–con, dòng hàng/số lượng/giá, đường dẫn nội bộ hoặc tên tệp ảnh/log, người ghi nhận và người xem xét. Không đủ điều kiện coi là bằng chứng khi chỉ có một ảnh “Status: Completed” không thấy chứng từ, số lượng hoặc nguồn.

### 10.1. Mẫu sổ kết quả dùng để so hai hệ thống

| Tiêu chí | Kỳ vọng chung | Quan sát Odoo | Quan sát ERPNext | Dẫn chiếu bằng chứng |
|---|---|---|---|---|
| Phiên bản và cấu hình | Ghi đủ E-01, E-02. | **Chưa chạy – điền sau khi thử.** | **Chưa chạy – điền sau khi thử.** | Mã E-01, E-02, ID môi trường. |
| PO-08 | 100 chiếc, 10.000.000. | Chưa chạy. | Chưa chạy. | E-03. |
| GR-81 | Nhận 60, còn nhận 40. | Chưa chạy. | Chưa chạy. | E-04. |
| C1: lượng có thể hóa đơn | 60 chiếc, 6.000.000. | Chưa chạy. | Chưa chạy. | E-05. |
| IV-81 | 60 chiếc, 6.000.000, tham chiếu đúng. | Chưa chạy. | Chưa chạy. | E-06. |
| NEG-02: nhập 61 | Chặn 1 chiếc vượt, tương đương 100.000. | Chưa chạy. | Chưa chạy. | E-07. |
| GR-82/IV-82 nếu tiếp tục | Thêm 40 chiếc, 4.000.000; kết thúc tổng 100/10.000.000. | Chưa chạy. | Chưa chạy. | E-08. |

**Các chữ “Chưa chạy” trong bảng là trạng thái mẫu của bài học**, không phải báo cáo đo thực tế cho một bản Odoo hoặc ERPNext nào. Khi thực hành, người học thay bằng số liệu quan sát và phân loại kết quả:

- **PASS:** hành vi thực tế và số liệu khớp tiêu chí, có bằng chứng đủ truy vết.
- **FAIL:** đã chạy đúng điều kiện, nhưng hành vi trái tiêu chí; có mã lỗi hoặc ảnh chứng minh.
- **BLOCKED:** môi trường, quyền hoặc dữ liệu không cho phép thực hiện bước; chưa kết luận khả năng sản phẩm.
- **NOT RUN:** chưa thao tác; không suy diễn từ hướng dẫn.
- **DOC ONLY:** chỉ đọc tài liệu của phiên bản có nêu nguồn, chưa kiểm chứng trên môi trường.

Một trạng thái **PASS** cho GR-81 không tự động kéo theo PASS cho kiểm tra 61 chiếc hoặc chống trùng hóa đơn: đó là các điều kiện kiểm soát khác nhau.

### 10.2. Mẫu biên bản gọn cho một checkpoint

~~~text
Lab ID: TM-08 / platform-comparison-lab-014
Platform: <Odoo hoặc ERPNext>
Version / edition / build: <ghi bản thực tế>
Application modules / customization: <ghi thực tế>
Environment ID: <mã môi trường thử>
Configuration: <tên, cấp và giá trị chính sách invoice theo receipt>
Business date: 04/06/2026       Checkpoint: C1, sau GR-81 trước IV-81
Observed at (Asia/Ho_Chi_Minh): <thời điểm thực tế>
Company / warehouse / supplier / item: TM01 / K01 / NCC-08 / HH-08
PO / receipt / invoice IDs: PO-08 / GR-81 / chưa ghi sổ IV-81
PO Qty: <quan sát>               Accepted receipt Qty: <quan sát>
Open receipt Qty: <quan sát>     Billable Qty now: <quan sát>
Billable Value VND: <quan sát>  Posted Invoice Qty at C1: <quan sát>
Expected: 100 / 60 / 40 / 60 / 6.000.000 / 0
Evidence IDs / files: <E-01 ... E-05>
Actual behavior: <ghi trung thực thao tác và số liệu>
Result: PASS | FAIL | BLOCKED | NOT RUN | DOC ONLY
Test owner / business reviewer: <vai trò/người xác nhận>
Open issues and next action: <ID, chủ xử lý, hạn>
~~~

Không lưu tài khoản/mật khẩu, token truy cập hoặc dữ liệu cá nhân trong bằng chứng. Nếu giao diện chứa thông tin riêng tư của người dùng thử, che những trường không cần để đối chiếu nhưng giữ các ID, lượng, giá và trạng thái cần thiết.

## 11. Đánh giá so sánh và ra quyết định triển khai

Một bảng so sánh hữu ích không chỉ trả lời “có tính năng hay không”, mà phân biệt **độ phù hợp với yêu cầu nghiệp vụ** và **công sức để đạt được yêu cầu** trong bản cấu hình được kiểm tra.

| Khía cạnh | Câu hỏi để so sánh | Dữ liệu bằng chứng |
|---|---|---|
| Chính sách lượng nhận | Có cách thiết lập hoặc quy trình tiêu chuẩn để chỉ ghi hóa đơn cho lượng đã nhận hợp lệ? | E-02, E-05 và NEG-01/02/05. |
| Nhận nhiều đợt | PO có giữ đúng 40 chiếc còn nhận sau GR-81 và nhận tiếp GR-82 không? | E-03, E-04, E-08. |
| Chống ghi trùng | Gửi lại receipt hoặc invoice có sinh thêm tồn kho/công nợ không? | NEG-03/04, ID chứng từ và kết quả đối soát. |
| Kiểm soát quyền | Có phân biệt người đặt, người nhận, người kiểm hóa đơn và người phê duyệt không? | Quyền thực tế, nhật ký duyệt, thử nghiệm theo vai trò. |
| Truy vết nghiệp vụ | Từ IV-81 lần ra được PO-08 và GR-81, số lượng, giá và thời điểm không? | Sơ đồ/chứng từ liên kết, log. |
| Tích hợp và dữ liệu | Có thể trích xuất ID, trạng thái và lượng để SIT/UAT, di chuyển và đối soát? | File/log thử, kết quả nhập/xuất dữ liệu. |
| Công sức xử lý chênh lệch | Muốn đạt dung sai 0 có cần thiết lập, phát triển hay thay đổi quy trình? | Hồ sơ cấu hình, fit-gap, ước lượng và người chịu trách nhiệm. |

**Không chấm điểm hai hệ thống dựa vào tên nút giống nhau.** Khi một bản triển khai có sẵn luồng tạo invoice theo receipt nhưng thiếu chặn hóa đơn vượt nhận qua đường nhập khác, phải ghi **kết quả kiểm thử cho từng đường**. Nếu giải pháp yêu cầu thay đổi cấu hình hoặc thêm kiểm soát, ước lượng tác động tới phân quyền, nhật ký, kiểm thử hồi quy và hỗ trợ vận hành.

Kết quả cuối cùng của lab nên là **một quyết định có điều kiện**, chẳng hạn: “Trong bản thử X, chính sách Y và vai trò Z, quy trình nhận GR-81 và lập IV-81 đạt checkpoint C1; phép thử vượt 61 chiếc chưa đạt và cần kiểm soát bổ sung trước khi nghiệm thu.” Đây là **mẫu câu**, không phải kết quả đã đo trên một nền tảng cụ thể.

## 12. Bài tự thực hành và gợi ý đối chiếu

### 12.1. Đề bài trên cùng dữ liệu TM-08

1. Ghi đủ thông tin phiên bản, build, cài đặt và chính sách hóa đơn của Odoo và ERPNext trên môi trường bạn sử dụng.
2. Chạy PO-08 ngày 02/06 với 100 chiếc HH-08 giá 100.000; dừng sau **GR-81 ngày 04/06 nhận 60 chiếc**. Lập bảng gồm số lượng đã đặt, đã nhận, còn nhận, đủ điều kiện hóa đơn và số tiền đủ điều kiện.
3. Lưu ít nhất E-01 đến E-05 cho **mỗi** nền tảng; ghi trạng thái đạt/chưa đạt hoặc không chạy với lý do.
4. Trong một nhánh đã khôi phục checkpoint C1, thử đưa **IV-81 thành 61 chiếc** với dung sai 0. Hệ thống có chặn ghi nhận không? Đính kèm bằng chứng.
5. Nếu tiếp tục đợt 2, chạy đúng **GR-82 ngày 07/06** theo phê duyệt tiếp tục đơn cũ và **IV-82**; đối chiếu tổng PO, tổng nhận và hóa đơn. Không được làm GR-82 như một đơn mua mới.
6. Viết nhận xét dựa trên bằng chứng: phần nào là khác biệt về **màn hình/quy trình**, phần nào là **khác biệt kiểm soát**, phần nào **chưa thể kết luận** vì thiếu quyền hoặc môi trường.

### 12.2. Tự đối chiếu số liệu và lập luận

| Câu hỏi | Kết quả dự kiến |
|---|---|
| PO-08 đặt bao nhiêu chiếc và giá trị bao nhiêu? | 100 chiếc; 10.000.000 VND. |
| Sau GR-81 có bao nhiêu chiếc thực nhận và còn mở? | Đã nhận 60; còn nhận 40. |
| Chính sách theo hàng đã nhận cho phép hóa đơn tối đa bao nhiêu ở C1? | 60 chiếc; 6.000.000 VND. |
| Khi IV-81 60 chiếc đã được ghi sổ, còn bao nhiêu đủ điều kiện hóa đơn ngay nếu chưa có GR-82? | 0; vẫn còn 40 chiếc phải nhận. |
| Nhánh IV-81 61 chiếc sai bao nhiêu khi dung sai 0? | Vượt 1 chiếc = 100.000 VND; không được ghi nhận như hóa đơn hợp lệ của ca. |
| Sau GR-82, trước IV-82, lượng đủ điều kiện hóa đơn thêm là bao nhiêu? | 40 chiếc; 4.000.000 VND. |
| Tổng nhận và tổng hóa đơn hàng HH-08 khi hoàn tất hai đợt? | 100 chiếc; IV-81 + IV-82 = 10.000.000 VND. |
| Có thể chấm “ERPNext đạt” hoặc “Odoo đạt” chỉ từ bảng dự kiến này không? | Không. Cần ảnh/log ở bản thực tế, cấu hình, vai trò và kết quả kiểm thử. |

Nếu người học thấy hai số “40” giống nhau trong bảng, cần xác định **40 còn phải nhận ở C1** khác với **40 đủ điều kiện hóa đơn ở C3**: đó là hai trạng thái khác nhau. Nếu sau IV-81 mà vẫn thấy có thể lập hóa đơn thêm 60 cho cùng receipt, cần kiểm tra chứng từ đã được duyệt, cách hệ thống cập nhật lượng hóa đơn và nguy cơ trùng.

## 13. Checklist trước khi nộp bằng chứng đối chứng

- [ ] Hai môi trường được ghi **đúng tên sản phẩm, phiên bản, edition/build, phân hệ và tùy chỉnh**; không ghi phiên bản ước đoán.
- [ ] Có bằng chứng **chính sách lập hóa đơn theo hàng đã nhận** và chứng cứ cho cách chính sách đó được thực thi.
- [ ] Hai nền tảng dùng **TM01, K01, NCC-08, HH-08, PO-08**, cùng VND, đơn giá và quy tắc thuế/chiết khấu bằng 0.
- [ ] Cả hai dừng đúng **C1: GR-81 nhận 60 chiếc ngày 04/06, trước IV-81**; chứng từ nhận đã hợp lệ.
- [ ] Đối chiếu được **đã đặt 100 / nhận 60 / còn nhận 40 / có thể hóa đơn 60 / giá trị 6.000.000**.
- [ ] Phân biệt **số còn nhận**, **số đủ điều kiện hóa đơn** và **số đã hóa đơn** tại mỗi checkpoint.
- [ ] Có ID và trạng thái chứng từ, thời điểm, tham chiếu PO–receipt–invoice, người thực hiện và đường dẫn bằng chứng.
- [ ] Có phép thử **61 chiếc** trong nhánh độc lập hoặc ghi rõ **chưa chạy**; không đánh dấu PASS khi thiếu kiểm soát.
- [ ] Nếu dùng GR-82, giữ đúng ngày 07/06, 40 chiếc và phê duyệt tiếp tục đơn cũ; không lẫn hold thanh toán vào chính sách hóa đơn.
- [ ] Không cộng IN-08 ngày 15/06, cước bán, thuế giả lập, ngân hàng PAY-08 hay giao dịch KH-08 vào giá trị checkpoint C1.
- [ ] Kết quả được ghi **PASS / FAIL / BLOCKED / NOT RUN / DOC ONLY** theo chứng cứ, không khẳng định hai sản phẩm có mặc định giống nhau.
- [ ] Các khoảng trống được chuyển thành **fit-gap**, người chịu trách nhiệm, kế hoạch cấu hình hoặc kiểm thử bổ sung trước nghiệm thu.

**Kết quả cần đạt:** một gói bằng chứng **có thể tái hiện** cho cùng tình huống **PO-08 → GR-81 → IV-81** trên Odoo và ERPNext, thể hiện rõ **phiên bản, chính sách lập hóa đơn, lượng nhận từng phần, số lượng còn mở và giá trị đủ điều kiện hóa đơn tại từng thời điểm**. Kết luận triển khai ERP phải dựa trên kết quả đã thử và khoảng trống cần xử lý, không dựa trên giả định rằng hai nền tảng vận hành giống nhau.
