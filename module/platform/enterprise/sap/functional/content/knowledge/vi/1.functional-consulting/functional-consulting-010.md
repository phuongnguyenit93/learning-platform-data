# Đọc ma trận phạm vi để phân biệt SAP Business One, SAP S/4HANA và các giải pháp vệ tinh

Khi một tài liệu ghi “SAP xử lý mua hàng, kho và kế toán”, thông tin đó chưa đủ để xác định chức năng nằm ở đâu. Doanh nghiệp có thể dùng SAP Business One làm ERP, dùng một phiên bản SAP S/4HANA làm ERP, hoặc kết hợp ERP với các hệ thống chuyên biệt. Cùng một tên quy trình cũng có thể được chia thành nhiều bước trên nhiều ứng dụng.

SAP functional cần đọc ma trận phạm vi để biết **sản phẩm nào, trong môi trường nào, chịu trách nhiệm cho bước nào và tạo ra dữ liệu hoặc chứng từ nào**. Đây là cơ sở để đặt đúng câu hỏi cấu hình, thiết kế tích hợp, kiểm thử và đối chiếu tài chính, chi phí, mua hàng, bán hàng, sản xuất và logistics.

Bài học tập trung vào phương pháp đọc phạm vi. Các ma trận dự án và số liệu bên dưới là giả định học tập; chúng không phải bảng chứng nhận tính năng hay quyền sử dụng của một gói SAP.

## 1. Định danh đúng ba nhóm đối tượng

### 1.1. SAP Business One

SAP giới thiệu SAP Business One là giải pháp ERP dành cho doanh nghiệp nhỏ và vừa, kết nối các hoạt động như kế toán, mua hàng, tồn kho, bán hàng và quan hệ khách hàng. Sản phẩm có phạm vi triển khai riêng; không thể chỉ dựa vào quy mô doanh nghiệp để suy ra toàn bộ chức năng cần có hoặc cách cấu hình. [Nguồn: SAP Business One](https://www.sap.com/products/erp/business-one.html).

Khi đọc phạm vi Business One, cần xác định phiên bản, nền tảng triển khai, bản địa hóa, thành phần bổ sung và giải pháp đối tác có trong dự án. Một chức năng được trình diễn có thể thuộc sản phẩm chuẩn, phần bổ sung hoặc một tích hợp đã được xây dựng riêng. Phải phân biệt các nguồn đó.

Ví dụ, tài liệu tính năng của SAP mô tả mối liên hệ giữa mua hàng, nhận hàng, tồn kho và hóa đơn phải trả trong Business One. Điều này là căn cứ khảo sát khả năng; chưa chứng minh rằng mọi quy tắc dung sai, phê duyệt hoặc ngoại lệ của một doanh nghiệp đã nằm trong thiết kế dự án. [Nguồn: các tính năng SAP Business One](https://www.sap.com/products/erp/business-one/features.html).

### 1.2. SAP S/4HANA

SAP S/4HANA cũng là ERP, nhưng cần đọc đúng sản phẩm và lựa chọn triển khai cụ thể. Tài liệu SAP phân biệt SAP S/4HANA Cloud Public Edition, SAP S/4HANA Cloud Private Edition và lựa chọn triển khai tại chỗ; phạm vi chức năng và cách mở rộng phải được kiểm tra theo lựa chọn áp dụng. [Nguồn: tổng quan SAP S/4HANA và lựa chọn triển khai](https://learning.sap.com/courses/customizing-core-settings-in-financial-accounting-in-sap-s4hana/getting-an-overview-of-sap-s-4hana-1).

Không nên dùng một cột duy nhất ghi “S/4HANA: có” để kết luận về mọi phiên bản. Cần biết chức năng nào, phiên bản phát hành nào, quốc gia nào, phạm vi được mua nào và quy trình nào đã được triển khai.

Các cách gọi như FI, CO, MM, SD hoặc PP thường được dùng để trao đổi về lĩnh vực nghiệp vụ trong dự án S/4HANA. Khi trao đổi sang Business One, phải ánh xạ lại theo quy trình và đối tượng thực tế; không tự mang nguyên tên cấu hình, mã giao dịch hoặc mô hình dữ liệu sang một sản phẩm khác.

### 1.3. Giải pháp vệ tinh và nền tảng tích hợp

Trong bài này, **giải pháp vệ tinh** là ứng dụng chuyên biệt kết nối với ERP trong một kiến trúc cụ thể. Đó là vai trò trong kiến trúc, không phải nhãn khẳng định ứng dụng nhỏ hoặc không quan trọng. Một hệ thống kho, cổng nhà cung cấp, ứng dụng sản xuất, CRM hoặc nền tảng phân tích có thể giữ vai trò đó tùy thiết kế.

Ứng dụng vệ tinh có thể là sản phẩm SAP, sản phẩm bên thứ ba hoặc ứng dụng do doanh nghiệp xây dựng. Ví dụ, SAP mô tả các giải pháp SAP Ariba trong phạm vi quản lý mua sắm và chi tiêu; phạm vi cụ thể cần đọc theo giải pháp được chọn. [Nguồn: giải pháp quản lý chi tiêu của SAP](https://www.sap.com/products/spend-management.html).

Nền tảng tích hợp là một loại thành phần khác. SAP Integration Suite cung cấp khả năng kết nối ứng dụng, dữ liệu và quy trình giữa các môi trường SAP và bên thứ ba. Có nền tảng tích hợp không tự có nghĩa là mọi luồng dữ liệu của dự án đã được xây dựng và vận hành. [Nguồn: SAP Integration Suite](https://www.sap.com/products/technology-platform/integration-suite/what-is-sap-integration-suite.html).

Một ứng dụng có tên SAP cũng không tự có nghĩa là nó nằm trong ERP đang sử dụng, dùng cùng dữ liệu hoặc cùng quyền sử dụng.

## 2. Không dùng tên công nghệ thay cho tên sản phẩm

Những mô tả sau thiếu thông tin để chốt phạm vi:

| Cách ghi chưa đủ | Vì sao chưa đủ | Cần bổ sung |
|---|---|---|
| “Hệ thống là SAP” | Chưa biết sản phẩm ERP và các ứng dụng liên quan | Tên sản phẩm, edition, phiên bản và môi trường |
| “Chạy HANA” | Thông tin về công nghệ dữ liệu không xác định toàn bộ ứng dụng nghiệp vụ | Tên ứng dụng và phạm vi triển khai |
| “Chạy trên cloud” | Chưa xác định sản phẩm, mô hình dịch vụ và quyền thay đổi | Lựa chọn triển khai cụ thể, trách nhiệm vận hành |
| “Có quản lý kho” | Có thể chỉ theo dõi tồn hoặc có thêm thực thi kho chuyên sâu | Từng bước nhận, xếp vị trí, lấy hàng, xác nhận và đối chiếu |
| “Có tích hợp chuẩn” | Chưa biết luồng nào, dữ liệu nào và điều kiện sử dụng nào | Kịch bản, đối tượng, phiên bản, trách nhiệm và bằng chứng kiểm thử |

Một ví dụ cần thận trọng là EWM. SAP phân biệt EWM được nhúng trong SAP S/4HANA và EWM triển khai phân tán. Vì vậy, không tự coi EWM luôn là một hệ thống vệ tinh tách biệt, cũng không tự coi mọi phạm vi kho đều đã có sẵn trong lõi ERP của dự án. [Nguồn: các lựa chọn triển khai EWM](https://help.sap.com/docs/r/9832125c23154a179bfa1784cdc9577a/latest/en-US/4ecb88b8b2422afee10000000a42189e.html).

Khi tên thương mại hoặc cách đóng gói thay đổi, hãy giữ định danh sản phẩm, phiên bản và tài liệu phạm vi áp dụng cho dự án. Không dùng một tên gọi mới để tự suy rằng hợp đồng hoặc hệ thống hiện tại đã thay đổi theo.

## 3. Tách sáu ý nghĩa thường bị gộp vào chữ “có”

Một dấu đánh dấu trong ma trận có thể mang những ý nghĩa rất khác nhau.

| Cấp độ | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| Khả năng sản phẩm | Sản phẩm/phiên bản có hỗ trợ chức năng này không? | Tài liệu chức năng đúng phiên bản, điều kiện và giới hạn |
| Quyền sử dụng | Doanh nghiệp có quyền dùng chức năng/thành phần này không? | Điều khoản và tài liệu thương mại có thẩm quyền |
| Phạm vi dự án | Dự án có cam kết triển khai chức năng này không? | Phạm vi, thiết kế và quyết định đã thống nhất |
| Thiết lập thực tế | Môi trường đã có cấu hình, dữ liệu và quyền cần thiết chưa? | Kiểm tra hệ thống và hồ sơ triển khai |
| Đã kiểm chứng | Hành vi đã được kiểm thử đúng dữ liệu và ngoại lệ chưa? | Ca kiểm thử và bằng chứng kết quả |
| Sẵn sàng vận hành | Có người dùng, hướng dẫn, giám sát và xử lý lỗi chưa? | Chuẩn bị vận hành, trách nhiệm và quy trình hỗ trợ |

Ví dụ: một khả năng sản phẩm được mô tả trong tài liệu không đồng nghĩa chức năng đó đã thuộc phạm vi dự án. Một chức năng có trong phạm vi cũng chưa chứng minh luồng tích hợp đã chạy thành công.

Không trộn bằng chứng giữa các cấp độ. Một ảnh màn hình không thay cho xác nhận quyền sử dụng; một dòng hợp đồng cũng không chứng minh cấu hình đã đúng.

## 4. Đọc tiêu đề, chú giải và điều kiện trước khi đọc từng ô

Trước khi so sánh Business One, S/4HANA và ứng dụng vệ tinh, kiểm tra chính ma trận đang nói về điều gì.

### 4.1. Kiểm tra định danh và hiệu lực

Ma trận cần có hoặc tham chiếu được:

- Tên sản phẩm, edition hoặc thành phần cụ thể.
- Phiên bản hoặc mốc phát hành liên quan.
- Môi trường: khảo sát, thiết kế, thử nghiệm hay vận hành.
- Quốc gia/bản địa hóa và phạm vi tổ chức áp dụng.
- Ngày hiệu lực, phiên bản tài liệu và người xác nhận.
- Nguồn bằng chứng cho các kết luận chưa hiển nhiên.

Nếu thiếu những thông tin làm thay đổi kết luận, ghi lại là cần làm rõ. Không tự lấp khoảng trống bằng kiến thức từ một dự án khác.

### 4.2. Đọc chú giải ký hiệu

Chữ “S” có thể là chuẩn sản phẩm, hệ thống nguồn hoặc phạm vi được hỗ trợ. Một ô màu xanh có thể chỉ là đã khảo sát, chưa phải đã được nghiệm thu. Chỉ dùng ý nghĩa mà tài liệu công bố.

Một bộ chú giải dễ đọc cho ma trận **vai trò thực hiện** có thể là:

| Nhãn | Ý nghĩa |
|---|---|
| Chủ | Chịu trách nhiệm chính cho bước hoặc dữ liệu được nêu |
| Phối hợp | Thực hiện một phần được chỉ rõ hoặc cung cấp/xử lý dữ liệu |
| Nhận | Nhận dữ liệu để hiển thị hoặc sử dụng, không làm chủ bước đó |
| Ngoài | Ngoài phạm vi đã xác nhận của kiến trúc minh họa |
| Chưa rõ | Chưa đủ bằng chứng để kết luận |

Đây không phải bộ ký hiệu chuẩn bắt buộc của SAP. Dự án có thể dùng bộ khác, miễn là nhất quán.

### 4.3. Tách vai trò khỏi cách đáp ứng

“ERP là chủ” và “chức năng chuẩn đáp ứng” là hai thông tin khác nhau. Một bước do ERP chịu trách nhiệm có thể cần cấu hình, mở rộng hoặc tích hợp.

Có thể thêm các cột riêng: cách đáp ứng dự kiến, điều kiện, khoảng trống, trạng thái xác nhận và bằng chứng. Đừng nhồi mọi ý nghĩa vào một dấu đánh dấu.

## 5. Đọc theo bước quy trình, không chỉ theo tên phân hệ

Các hàng như “mua hàng”, “sản xuất” hoặc “logistics” thường quá rộng. Hãy chia đến mức có đầu vào, hành động và đầu ra kiểm chứng được.

Ví dụ quy trình mua hàng:

```text
Yêu cầu mua
→ lựa chọn/phê duyệt nguồn mua
→ đơn mua
→ thông tin giao hàng
→ nhận hàng vật lý
→ ghi nhận nhập kho trong ERP
→ ghi sổ hóa đơn
→ thanh toán
→ đối chiếu và báo cáo
```

Một cổng nhà cung cấp có thể nhận thông tin giao hàng nhưng không ghi sổ tồn kho. Một hệ thống kho có thể xác nhận nhận vật lý nhưng ERP mới chịu trách nhiệm giá trị tồn và bút toán. Một ứng dụng phân tích có thể hiển thị tất cả các bước nhưng không tạo ra chứng từ nguồn.

Với sản xuất, cần tách kế hoạch, lệnh, cấp phát, xác nhận thực hiện, nhập thành phẩm và xử lý giá trị theo thiết kế. Với bán hàng, cần tách đơn bán, giao hàng, xuất kho, hóa đơn và phải thu. Mức chia nhỏ này giúp tìm đúng ranh giới giữa các hệ thống.

## 6. Ma trận minh họa cho một kiến trúc dùng S/4HANA

Giả sử doanh nghiệp B sử dụng:

- Một hệ thống S/4HANA đã được định danh cụ thể trong hồ sơ dự án, làm lõi ERP.
- Cổng nhà cung cấp để trao đổi thông tin giao hàng và hồ sơ hóa đơn.
- WMS bên thứ ba để thực thi các hoạt động kho.
- MES để thu thập và xử lý một số sự kiện thực hiện sản xuất.
- Ứng dụng phân tích để đọc và trình bày số liệu.

Các vai trò dưới đây là **quyết định kiến trúc giả định**, không phải giới hạn hoặc tính năng mặc định của các sản phẩm được nhắc đến.

| Bước/đối tượng | Lõi S/4HANA | Cổng NCC | WMS | MES | Phân tích |
|---|---|---|---|---|---|
| Dữ liệu vật tư dùng cho kế toán và kế hoạch | Chủ | Nhận phần cần dùng | Nhận phần cần dùng | Nhận phần cần dùng | Nhận |
| Đơn mua được phép thực hiện | Chủ | Nhận | Nhận phần cần dùng | Ngoài | Nhận |
| Thông tin giao hàng từ NCC | Nhận và sử dụng | Chủ khâu tiếp nhận | Phối hợp | Ngoài | Nhận nếu có phạm vi |
| Xác nhận nhận vật lý | Nhận để ghi nhận nghiệp vụ ERP | Nhận trạng thái nếu có | Chủ | Ngoài | Nhận |
| Ghi nhận lượng và giá trị nhập kho ERP | Chủ | Ngoài | Phối hợp bằng xác nhận nguồn | Ngoài | Nhận |
| Ghi sổ hóa đơn và công nợ | Chủ | Phối hợp hồ sơ đầu vào | Ngoài | Ngoài | Nhận |
| Xác nhận thực hiện sản xuất | Phối hợp theo luồng đã thiết kế | Ngoài | Phối hợp khi có liên quan | Chủ phần thực thi được giao | Nhận |
| Báo cáo quản trị xuyên hệ thống | Cung cấp dữ liệu | Cung cấp phần có phạm vi | Cung cấp phần có phạm vi | Cung cấp phần có phạm vi | Chủ trình bày theo định nghĩa |

### 6.1. Cách đọc một hàng

Hàng “xác nhận nhận vật lý” cho biết WMS chịu trách nhiệm xác nhận nguồn trong kiến trúc này. Nhưng để hoàn tất nhập kho ERP, cần thêm hàng tiếp theo: ERP tiếp nhận và ghi nhận lượng/giá trị theo quy tắc.

Cần hỏi tiếp:

- Xác nhận nào từ WMS kích hoạt ghi nhận trong ERP?
- ERP phản hồi trạng thái đã nhận thông điệp hay đã ghi sổ thành công?
- Nếu xử lý lỗi, ai sửa và ai gửi lại?
- Một thông điệp gửi lại có tạo chứng từ trùng không?
- Hủy hoặc sửa lần nhận được thể hiện bằng sự kiện nào?

Một dấu “Phối hợp” chỉ có ý nghĩa khi phần việc phối hợp được giải thích.

### 6.2. Cách đọc theo cột

Cột cổng NCC cho thấy ứng dụng này tham gia tiếp nhận hồ sơ, không có trách nhiệm ghi sổ công nợ trong ví dụ. Vì vậy, trạng thái “đã gửi hóa đơn” trên cổng chưa đồng nghĩa ERP đã có công nợ.

Cột phân tích cho thấy ứng dụng nhận dữ liệu để trình bày. Một số tiền trên báo cáo phải truy được về nguồn và thời điểm cập nhật; không xem ứng dụng phân tích là nơi tự quyết số tiền cần hạch toán.

### 6.3. Tìm hai dạng khoảng trống

**Không có nơi chịu trách nhiệm:** nếu không ứng dụng nào làm chủ bước xử lý lỗi nhập kho, quy trình có thể dừng dù đường đi thành công đã được thiết kế.

**Nhiều nơi cùng làm chủ một tác động:** nếu WMS và ERP đều độc lập tạo tác động tăng tồn được tính như hai lần nhận, có nguy cơ ghi trùng. Có thể có hai bản ghi phản ánh cùng một sự kiện ở hai hệ thống, nhưng quan hệ và nơi chịu trách nhiệm cho từng loại tồn phải rõ.

## 7. Cùng phương pháp với một kiến trúc dùng Business One

Giả sử doanh nghiệp A dùng Business One làm ERP và một hệ thống kho ngoài. Ma trận giả định có thể là:

| Bước | Business One | Kho ngoài | Điều cần xác nhận |
|---|---|---|---|
| Quản lý đơn mua thuộc phạm vi dự án | Chủ | Nhận phần cần dùng | Định danh dòng, đơn vị và dữ liệu gửi sang |
| Nhận hàng vật lý | Nhận kết quả | Chủ | Nguồn xác nhận và trường hợp sai lượng |
| Ghi nhận nghiệp vụ nhập kho và tác động giá trị | Chủ | Phối hợp | Chứng từ đích, phản hồi và xử lý gửi lại |
| Ghi nhận hóa đơn phải trả | Chủ | Ngoài | Tham chiếu nhận hàng/đơn mua và kiểm tra liên quan |
| Báo cáo chênh lệch kho | Phối hợp nguồn ERP | Phối hợp nguồn vật lý | Ai làm chủ đối chiếu, khóa và thời điểm |

Không lấy bảng này để khẳng định Business One chỉ làm được các bước trên. Đây là phạm vi của một kiến trúc giả định. Cũng không dùng ma trận S/4HANA làm bằng chứng rằng Business One có cùng đối tượng, cấu hình hoặc hành vi ngoại lệ.

Khi so sánh hai phương án, giữ **cùng yêu cầu nghiệp vụ và tiêu chí kiểm thử**, sau đó kiểm tra từng phương án đáp ứng bằng gì. Đó mới là cách so có ý nghĩa.

Ví dụ yêu cầu “nhận hàng một phần và hóa đơn một phần phải đối chiếu được” cần được chia thành các tiêu chí về lượng nhận, lượng đã lập hóa đơn, giá trị, bút toán và tham chiếu. Không kết luận chỉ vì cả hai cột đều có dấu “quản lý mua hàng”.

## 8. Từ ô phạm vi đến dữ liệu, chứng từ và bút toán

Một ma trận tốt phải nối được với thiết kế chi tiết.

| Nội dung cần chốt | Ví dụ với nhận hàng từ WMS sang ERP |
|---|---|
| Dữ liệu chủ | Mã vật tư, đơn vị tính, kho, quy đổi và phạm vi tổ chức |
| Khóa liên kết | Hệ thống nguồn, mã sự kiện, dòng nguồn, đơn mua/dòng mua và chứng từ ERP đích |
| Nội dung thông điệp | Lượng nhận, đơn vị, ngày nghiệp vụ và các thuộc tính bắt buộc |
| Trạng thái | Đã gửi, đã tiếp nhận, đã kiểm tra, đã ghi sổ hoặc lỗi |
| Chứng từ kết quả | Định danh chứng từ nhập kho và tham chiếu kế toán nếu có |
| Quy tắc chống trùng | Cách nhận diện gửi lại cùng sự kiện và ngăn ghi nhận lần hai |
| Sửa/hủy | Quan hệ giữa sự kiện sửa/hủy và sự kiện gốc |
| Đối chiếu | So lượng vật lý, lượng ERP và giá trị theo cùng phạm vi |

Không ghép chứng từ giữa các hệ thống chỉ theo số tiền hoặc tên vật tư. Giữ khóa nguồn và khóa đích; một số chứng từ có thể chỉ duy nhất khi đi kèm năm, mã công ty, số dòng hoặc định danh hệ thống.

Trong triển khai thực tế, cũng phải xác nhận giao diện được phép sử dụng, điều kiện phiên bản và các giới hạn của nó. Tên sản phẩm hoặc một nhãn “API chuẩn” không thay cho thiết kế luồng cụ thể.

## 9. Tình huống số liệu: phân biệt hoàn tất kho và hoàn tất kế toán

Dùng bộ dữ liệu độc lập sau:

- Đơn mua 1.000 kg vật tư, đơn giá 50.000 VND/kg.
- WMS xác nhận nhận vật lý 800 kg bằng sự kiện RC01.
- ERP nhận sự kiện và ghi sổ nhập kho 800 kg, giá trị 40.000.000 VND.
- Hóa đơn được ghi sổ cho 700 kg, cùng đơn giá, giá trị 35.000.000 VND.
- Không có thuế, phí, ngoại tệ, chênh lệch giá, xuất dùng, hủy hoặc nghiệp vụ khác.
- Giả định mua nhập kho có định giá; giá trị nhận bằng lượng nhân đơn giá. Tài khoản được gọi theo chức năng, không ấn định số hiệu.

Ma trận của tình huống giao WMS trách nhiệm xác nhận vật lý; ERP chịu trách nhiệm ghi nhận giá trị và kế toán.

Kết quả kế toán mong đợi trong mô hình này:

| Sự kiện | Nợ | Có |
|---|---|---|
| Nhận 800 kg | Hàng tồn kho 40.000.000 | GR/IR 40.000.000 |
| Hóa đơn 700 kg | GR/IR 35.000.000 | Phải trả NCC 35.000.000 |

Sau hai bước:

```text
Lượng chưa nhận = 1.000 - 800 = 200 kg.
Lượng đã nhận chưa lập hóa đơn = 800 - 700 = 100 kg.
GR/IR còn Có = 40.000.000 - 35.000.000 = 5.000.000 VND.
```

Nếu WMS báo “đã nhận đủ phần giao 800 kg” nhưng ERP chưa ghi sổ, phần thực thi kho đã hoàn tất trong WMS, còn quy trình ghi nhận ERP chưa hoàn tất. Nếu ERP đã nhập kho nhưng hóa đơn mới 700 kg, số dư GR/IR có lời giải thích nghiệp vụ trong bộ giả định này.

Nếu ứng dụng phân tích báo số khác, cần kiểm tra nguồn và thời điểm cập nhật trước khi kết luận bút toán sai.

### Kiểm tra gửi lại thông điệp

Giả sử RC01 được gửi lại vì bên gửi không nhận được phản hồi. Yêu cầu mục tiêu là cùng một sự kiện nguồn chỉ tạo một lần nhận ERP.

- Lượng nhận ERP vẫn là 800 kg, không thành 1.600 kg.
- Giá trị nhận vẫn là 40.000.000 VND, không thành 80.000.000 VND.
- Có thể tìm được quan hệ RC01 với chứng từ đích và trạng thái đã xử lý.

Đây là tiêu chí nghiệp vụ cho luồng tích hợp, không khẳng định một sản phẩm mặc định đã có đúng cơ chế chống trùng cần dùng. Phải kiểm chứng thiết kế thực tế.

Một sự kiện sửa hoặc hủy hợp lệ cũng không được loại bỏ như bản gửi trùng. Thiết kế phải phân biệt gửi lại cùng sự kiện với một sự kiện mới có quan hệ điều chỉnh sự kiện cũ.

## 10. Nhận diện những kết luận sai thường gặp

| Kết luận dễ gặp | Vấn đề | Cách đọc lại |
|---|---|---|
| “Cùng là SAP nên dữ liệu tự đồng bộ” | Chưa có luồng, ánh xạ và trách nhiệm | Xem từng giao diện và trạng thái xử lý |
| “Có chức năng trong tài liệu nên dự án đã bao gồm” | Gộp khả năng sản phẩm với cam kết dự án | Kiểm tra phạm vi và điều kiện áp dụng |
| “S/4HANA luôn bao gồm mọi khả năng vệ tinh” | Chưa phân biệt sản phẩm, thành phần và quyền dùng | Định danh từng thành phần cụ thể |
| “Business One không có quy trình này” | Có thể chưa kiểm tra chuẩn, phần bổ sung và yêu cầu chi tiết | Đánh giá theo tiêu chí, nguồn và phiên bản |
| “Hệ thống kho báo thành công là đã hạch toán” | Thành công ở hai hệ thống có thể khác nhau | Kiểm tra chứng từ và phản hồi nghiệp vụ ERP |
| “Báo cáo hiển thị đủ thì luồng đã hoàn tất” | Dữ liệu có thể chậm, gộp sai hoặc lấy từ trạng thái chưa ghi sổ | Truy vết nguồn và thời điểm |
| “Chuyển Business One sang S/4HANA chỉ là đổi tên hoặc màn hình” | Bỏ qua mô hình dữ liệu, quy trình và chuyển đổi | Đánh giá như một phạm vi chuyển đổi có ánh xạ và kiểm thử |

Tránh cả hai cực đoan: gán mọi yêu cầu vào ERP chỉ vì đó là hệ thống lõi, hoặc đưa ngay sang ứng dụng vệ tinh khi chưa kiểm tra khả năng ERP. Trước hết cần xác định yêu cầu, ranh giới trách nhiệm và bằng chứng đáp ứng.

## 11. Làm gì khi ma trận mâu thuẫn hoặc thiếu thông tin?

Giả sử ma trận ghi “WMS chịu trách nhiệm nhập kho”, còn tài liệu kế toán ghi “ERP tạo chứng từ nhận hàng”. Hai câu chưa chắc mâu thuẫn: câu đầu có thể nói về nhận vật lý, câu sau nói về ghi nhận nghiệp vụ và giá trị.

Functional nên:

1. Tách tên bước thành hành động cụ thể và đầu ra.
2. Xác định ý nghĩa từng trạng thái và đối tượng dữ liệu.
3. Nêu điểm giao giữa hệ thống nguồn và đích.
4. Ghi rõ ai chịu trách nhiệm khi dữ liệu không sang hoặc bị từ chối.
5. Cập nhật ma trận và thiết kế liên quan sau khi các bên thống nhất.

Nếu vẫn là mâu thuẫn thực sự, lưu câu hỏi, các phương án, tác động và người có quyền quyết định. Không chọn một cách hiểu rồi trình bày như phạm vi đã được chấp thuận.

Nguồn bằng chứng cũng phải đúng câu hỏi: tài liệu sản phẩm trả lời khả năng; hồ sơ thương mại trả lời quyền sử dụng; thiết kế trả lời trách nhiệm; kiểm thử trả lời hành vi thực tế. Những nguồn này bổ sung cho nhau.

## 12. Bài tập tự đọc ma trận

Một doanh nghiệp dùng Business One làm ERP, cổng bán hàng trực tuyến và WMS ngoài. Ma trận hiện ghi:

| Bước | Business One | Cổng bán | WMS |
|---|---|---|---|
| Tiếp nhận yêu cầu đặt hàng | Nhận | Chủ | Ngoài |
| Tạo đơn bán được phép thực hiện | Chủ | Phối hợp | Nhận |
| Lấy hàng và xác nhận số lượng thực xuất | Nhận | Nhận trạng thái | Chủ |
| Ghi nhận xuất kho ERP | Chủ | Ngoài | Phối hợp |
| Ghi nhận hóa đơn và phải thu | Chủ | Nhận kết quả | Ngoài |
| Xử lý lỗi khi xác nhận xuất không sang ERP | Chưa rõ | Ngoài | Chưa rõ |

Đây là phân công giả định của dự án, không phải tuyên bố khả năng chung của sản phẩm.

Trước khi xem phần đối chiếu, hãy trả lời:

1. Đơn hàng trên cổng có đồng nghĩa đơn bán đã đủ điều kiện thực hiện trong ERP không?
2. WMS báo đã xuất hàng có đủ bằng chứng rằng ERP đã ghi nhận xuất kho không?
3. Khoảng trống quan trọng trong ma trận là gì?
4. Cần bổ sung những khóa nào để truy vết một lần xuất từ WMS đến ERP?
5. Đề xuất một ca kiểm thử khi xác nhận xuất được gửi lại.

### Tự đối chiếu

Đơn hàng trên cổng là đầu vào; cần xác nhận điều kiện và kết quả tạo đơn bán ERP. Trạng thái đã xuất trong WMS cũng chỉ chứng minh bước thực thi được giao cho WMS; phải tìm chứng từ và kết quả xử lý ERP để xác nhận bước ghi nhận tương ứng.

Khoảng trống rõ nhất là trách nhiệm xử lý lỗi tại giao điểm WMS–ERP. Cần xác định ai phát hiện, ai sửa dữ liệu, ai cho phép gửi lại, trạng thái nào được trả về và thời hạn xử lý theo thỏa thuận vận hành.

Các khóa cần có gồm hệ thống nguồn, mã sự kiện và dòng WMS, tham chiếu đơn/giao hàng liên quan, định danh chứng từ ERP và những phần bổ sung cần thiết để khóa là duy nhất trong nguồn dữ liệu đang dùng.

Ca kiểm thử gửi lại: cho trước một xác nhận xuất đã tạo chứng từ ERP thành công; khi gửi lại cùng sự kiện; thì không tạo thêm một lần giảm tồn, đồng thời tra được chứng từ đích đã có. Nếu là hủy hoặc điều chỉnh, phải dùng kịch bản riêng với quan hệ đến sự kiện gốc.

## 13. Kết quả cần có sau khi đọc ma trận

Bạn cần xác định được ERP nào đang được dùng, phạm vi sản phẩm và dự án nào đang áp dụng, ứng dụng nào làm chủ mỗi bước, dữ liệu nào phải trao đổi và bằng chứng nào xác nhận hoàn tất.

Đối với SAP functional, ma trận chỉ phát huy tác dụng khi nối được với dữ liệu chủ, chứng từ vận hành và bút toán. Khi thấy một số lượng, công nợ hoặc chi phí sai, bạn có thể dùng ranh giới đã xác định để chọn đúng nơi kiểm tra: nguồn dữ liệu, bước vận hành, luồng tích hợp hay logic ghi nhận trong ERP. Nhờ đó, tên Business One, S/4HANA hoặc một giải pháp vệ tinh trở thành thông tin cụ thể phục vụ công việc thay vì một nhãn chung khó kiểm chứng.