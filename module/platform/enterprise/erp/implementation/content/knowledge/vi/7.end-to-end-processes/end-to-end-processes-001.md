# Order-to-cash từ tiếp nhận đơn đến giao hàng, ghi nhận và thu tiền

## 1. Order-to-cash là gì và vì sao phải triển khai xuyên suốt?

**Order-to-cash (O2C)** là chuỗi nghiệp vụ từ khi doanh nghiệp tiếp nhận và chấp nhận yêu cầu mua hàng của khách, thực hiện cam kết giao hàng hoặc cung cấp dịch vụ, xác định nghĩa vụ lập chứng từ/ghi nhận doanh thu và công nợ, đến khi thu tiền, đối soát và xử lý hết các khoản còn mở. O2C đi qua nhiều phòng ban: bán hàng, quản lý tín dụng, kho, giao nhận, kế toán, ngân quỹ, chăm sóc khách hàng và công nghệ thông tin.

Một dự án triển khai ERP có thể cấu hình riêng từng phân hệ *Sales*, *Inventory/Warehouse*, *Finance/Accounts Receivable* và *General Ledger* tương đối tốt nhưng vẫn thất bại ở **điểm nối giữa các phân hệ**. Ví dụ, đơn đã xuất kho nhưng không tạo hóa đơn; hóa đơn đã lập nhưng khách hàng trả tiền không được phân bổ; một lần gửi lại API tạo hai đơn; trả hàng được ghi ở kho mà chưa lập chứng từ điều chỉnh công nợ. Những lỗi này chỉ bộc lộ khi kiểm thử **luồng từ đầu đến cuối**.

Trong phạm vi **ERP_IMPLEMENTATION**, O2C là một quy trình mẫu để liên kết lựa chọn giải pháp, phân tích chênh lệch (*fit-gap*), thiết kế tích hợp và phân quyền, chuyển đổi và đối soát dữ liệu, kiểm thử liên phòng ban, cutover, nghiệm thu và hỗ trợ sau go-live.

**Mục tiêu học tập**

1. Mô tả các bước O2C, dữ liệu đầu vào/đầu ra và trách nhiệm của từng bộ phận.
2. Phân biệt đơn bán hàng, phiếu giao/xuất kho, hóa đơn, bút toán doanh thu, công nợ và khoản thu tiền.
3. Thiết kế các điểm kiểm soát nghiệp vụ, tích hợp và truy vết khi giao một phần, thu nhiều lần, trả hàng hoặc phát sinh lỗi.
4. Lập kịch bản kiểm thử xuyên phòng ban, bộ đối soát khi chuyển hệ thống và tiêu chí nghiệm thu O2C.
5. Giải thích một ca O2C bằng số lượng, chứng từ và số tiền mà không cộng trùng hoặc bỏ sót.

## 2. Ranh giới của O2C và các hệ thống tham gia

O2C thường bắt đầu từ **đơn đặt hàng/yêu cầu mua hàng của khách đã được tiếp nhận** và kéo dài đến lúc các nghĩa vụ giao hàng, lập chứng từ, thu tiền, xử lý khiếu nại/hoàn trả và đối soát liên quan được hoàn tất. Trong doanh nghiệp có CRM hoặc thương mại điện tử, khâu báo giá và cơ hội bán hàng là đầu vào gần kề; phạm vi hợp đồng ERP phải xác định điểm nào được coi là bắt đầu O2C.

| Thành phần | Vai trò trong O2C | Dữ liệu thường trao đổi |
|---|---|---|
| **CRM, cổng đặt hàng, POS hoặc kênh EDI** | Tiếp nhận yêu cầu, quản lý khách hàng, báo giá và đơn từ kênh bán | Khách hàng, địa chỉ, điều kiện thương mại, mã đơn kênh nguồn, dòng hàng, giá và ưu đãi. |
| **ERP Sales / Order Management** | Kiểm tra, phê duyệt và quản lý vòng đời đơn | Sales order, hạn mức, trạng thái xác nhận, cam kết giao, giá, thuế theo cấu hình. |
| **ERP Inventory / WMS** | Kiểm tra khả dụng, giữ hàng, soạn hàng, xuất kho và quản lý hoàn trả | ATP, tồn vị trí/lô/serial, phiếu pick/pack, chứng từ xuất và nhập trả. |
| **TMS / đơn vị vận chuyển** | Lập lệnh giao, vận chuyển và xác nhận kết quả giao | Mã vận đơn, thời điểm nhận hàng, số lượng giao thành công, proof of delivery (POD), lý do giao thất bại. |
| **ERP Billing / Tax** | Tạo chứng từ bán hàng, hóa đơn và điều chỉnh phù hợp quy định | Hóa đơn, tham chiếu đơn/giao hàng, thuế, chiết khấu, hóa đơn điều chỉnh/credit note theo chính sách áp dụng. |
| **ERP Accounts Receivable (AR)** | Theo dõi công nợ theo khách, hóa đơn, hạn thanh toán; đối trừ và xử lý ngoại lệ | Khoản phải thu, ngày đến hạn, khoản thu chưa phân bổ, ghi giảm công nợ, đối chiếu khách hàng. |
| **Ngân hàng/cổng thanh toán và kế toán tiền** | Xác nhận nhận tiền, phí và đối soát với AR | Sao kê, giao dịch thanh toán, tham chiếu, số tiền, tiền tệ và ngày giá trị. |
| **General Ledger (GL), báo cáo và kiểm soát** | Ghi sổ và đối chiếu các tài khoản tổng hợp | Phải thu, doanh thu, thuế, hàng tồn kho, giá vốn, tiền, bút toán điều chỉnh. |

**Phân biệt luồng vật lý, luồng chứng từ và luồng tiền:** hàng có thể giao nhiều chuyến; một hóa đơn có thể được tạo cho một hoặc nhiều chuyến tùy thiết kế; khách có thể trả trước, trả nhiều lần hoặc một khoản trả cho nhiều hóa đơn. Vì vậy, không nên thiết kế O2C bằng giả định “một đơn = một lần giao = một hóa đơn = một lần trả tiền”.

### Sơ đồ tổng quan

~~~mermaid
flowchart LR
    A["Khách/Kênh bán<br/>Yêu cầu đặt hàng"] --> B["ERP Sales<br/>Kiểm tra và xác nhận đơn"]
    B --> C["Tồn kho/ATP<br/>Giữ và chuẩn bị hàng"]
    C --> D["WMS/Vận chuyển<br/>Xuất và xác nhận giao"]
    D --> E["Billing/Kế toán<br/>Hóa đơn và ghi nhận"]
    E --> F["AR<br/>Theo dõi khoản phải thu"]
    G["Ngân hàng/Cổng thanh toán"] --> H["Thu và phân bổ tiền"]
    F --> H
    H --> I["Đối soát/GL<br/>Đóng công nợ"]
    D --> J["Trả hàng/Khiếu nại"]
    J --> K["Nhập trả/Điều chỉnh"]
    K --> E
    B -. "Cập nhật trạng thái" .-> A
    I -. "Báo cáo và phản hồi" .-> A
~~~

Sơ đồ là **luồng logic tham khảo**, không bắt buộc mọi doanh nghiệp xuất hóa đơn sau giao hàng hoặc chỉ được nhận tiền sau khi lập hóa đơn. Thời điểm chuyển giao quyền kiểm soát hàng hóa/dịch vụ, lập hóa đơn, ghi nhận doanh thu và nghĩa vụ thuế phải theo điều kiện hợp đồng, chính sách kế toán và quy định áp dụng. Khi cấu hình ERP, các thời điểm này cần được thiết kế **riêng nhưng có liên kết chứng từ**.

## 3. Các bước O2C: điều kiện vào, xử lý và kết quả

### Bước 1. Tiếp nhận, chuẩn hóa và kiểm tra đơn đặt hàng

Đơn có thể đến từ nhân viên bán hàng, CRM, website, EDI, POS hoặc hệ thống bên thứ ba. ERP nhận **mã tham chiếu duy nhất của nguồn**, định danh khách hàng, đơn vị bán, điều khoản thanh toán, địa chỉ giao/lập hóa đơn, sản phẩm, số lượng, đơn giá, chiết khấu, tiền tệ và ngày yêu cầu giao.

**Kiểm tra bắt buộc phụ thuộc mô hình kinh doanh:** khách có hợp lệ/đang hoạt động không; người nhập có quyền không; mã hàng và đơn vị tính có tồn tại không; giá/chiết khấu nằm trong chính sách không; thuế và thông tin xuất hóa đơn có đủ không; dữ liệu có bị gửi trùng không; sản phẩm có bị hạn chế bán không.

**Kết quả:** đơn nháp hoặc đơn đã tiếp nhận có ID trong ERP; sai lệch được trả về kênh nguồn bằng mã lỗi/đường xử lý cụ thể. Không tự đánh dấu đơn là được chấp nhận chỉ vì API trả HTTP thành công.

### Bước 2. Xác nhận điều kiện bán, tín dụng và khả năng đáp ứng

Với bán chịu B2B, bộ phận được phân quyền có thể đánh giá hạn mức, công nợ quá hạn, điều kiện thanh toán, khách hàng bị giữ đơn (*credit hold*), yêu cầu bảo lãnh hoặc phê duyệt ngoại lệ. Đồng thời, nhóm bán hàng/kho kiểm tra **available-to-promise (ATP)** và ngày giao có thể cam kết.

Hạn mức tín dụng có thể xét theo **công nợ đang mở + đơn hàng chưa lập hóa đơn + rủi ro được cấu hình**, nhưng công thức phải do doanh nghiệp phê duyệt; không dùng một công thức chung cho mọi công ty. Với bán trả trước, điều kiện giữ hàng có thể gắn với khoản đặt cọc hoặc kết quả xác thực thanh toán.

**Kết quả:** đơn được xác nhận, bị giữ để bổ sung thông tin, bị từ chối, hoặc được chấp thuận có điều kiện bởi người có thẩm quyền. Hệ thống lưu được lý do, người phê duyệt, ngày và phiên bản điều kiện thương mại.

### Bước 3. Phân bổ tồn kho và lập kế hoạch giao hàng

Sau khi đơn đủ điều kiện, ERP/WMS tính khả dụng theo kho, vị trí, lô/hạn dùng/serial và đơn vị tính; có thể **giữ tồn (reserve)**, hẹn giao, chuyển kho hoặc chia đơn thành nhiều chuyến. ATP là khả năng cam kết; **tồn khả dụng không luôn bằng tồn vật lý** vì có hàng đã giữ cho đơn khác, hàng lỗi, hàng chưa kiểm định hoặc hàng đang vận chuyển.

Đầu ra thường là lịch giao, phiếu chuẩn bị hàng hoặc lệnh thực hiện (*fulfillment order*). Việc giữ tồn chưa đồng nghĩa hàng đã xuất kho; cần trạng thái khác nhau để tránh ghi giảm tồn hai lần.

### Bước 4. Soạn hàng, đóng gói, xuất kho và xác nhận giao

WMS ghi nhận hàng đã lấy (*pick*), đóng gói (*pack*) và xuất (*goods issue/dispatch*) kèm chứng từ, kho, thời điểm, số lượng thực tế, mã lô/serial khi cần. Hệ thống vận chuyển có thể gửi trạng thái đang giao, giao thành công, giao thiếu, khách từ chối hoặc trả về.

Doanh nghiệp phải phân biệt **đã xuất khỏi kho** và **khách đã nhận/đủ điều kiện chuyển giao quyền kiểm soát**. Hai sự kiện có thể khác ngày hoặc khác trạng thái. Thiết kế ghi nhận giá vốn, giảm tồn và doanh thu phải bám vào chính sách đã được phê duyệt, điều khoản giao hàng và quy trình kế toán.

**Bằng chứng:** phiếu xuất, danh sách pick/pack, mã vận đơn, xác nhận giao (POD), log sự kiện, đối chiếu số lượng đặt – số lượng xuất – số lượng nhận. Nếu giao một phần, phần còn lại vẫn có trạng thái riêng.

### Bước 5. Lập hóa đơn/chứng từ điều chỉnh và ghi nhận kế toán

Theo mô hình được phép áp dụng, hóa đơn có thể được lập từ đơn, chứng từ xuất/giao hàng hoặc các mốc hoàn thành dịch vụ. ERP phải lưu quan hệ giữa **dòng đơn**, **dòng giao hàng**, **dòng hóa đơn** và **bút toán** để kiểm tra giá, số lượng, thuế và các đợt xuất.

Không nên mặc định **ngày xuất hóa đơn = ngày ghi nhận doanh thu**. Việc ghi nhận doanh thu phụ thuộc nghĩa vụ thực hiện và thời điểm chuyển giao quyền kiểm soát theo chính sách và chuẩn mực kế toán áp dụng; hóa đơn và thuế có thể có quy tắc thời điểm riêng. Thiết kế cần phân biệt tiền khách trả trước, doanh thu chưa thực hiện (nếu áp dụng), phải thu, doanh thu, thuế và giá vốn.

**Kết quả:** chứng từ hợp lệ có số/định danh, trạng thái phát hành, tham chiếu nghiệp vụ, sổ AR/GL cập nhật đúng bút toán. Đối với hóa đơn điện tử, nghĩa vụ phát hành, điều chỉnh và hủy phải theo quy định của thị trường triển khai và hệ thống hóa đơn liên quan.

### Bước 6. Quản lý công nợ và thu hồi khoản phải thu

AR theo dõi các khoản mở theo khách, hóa đơn, kỳ hạn, loại tiền, bộ phận phụ trách và tình trạng tranh chấp. Doanh nghiệp có thể chạy báo cáo tuổi nợ (*aging*), nhắc thanh toán, đối chiếu công nợ và thực hiện các bước thu hồi theo chính sách.

Điều quan trọng là phân biệt:

- **Công nợ đã đến hạn/chưa đến hạn** theo điều khoản thanh toán.
- **Khoản đang tranh chấp** do giao thiếu, sai giá, chất lượng hoặc điều chỉnh chưa hoàn tất.
- **Khoản đã thu nhưng chưa đối trừ** do thiếu mã tham chiếu hoặc người trả tiền khác với người mua.
- **Tiền ứng trước/đặt cọc** chưa đủ điều kiện hoặc chưa được phân bổ cho hóa đơn.

Không tự xóa nợ hay đóng hóa đơn chỉ vì nhân viên báo khách “đã chuyển tiền” nếu thiếu bằng chứng ngân hàng/cổng thanh toán theo quy trình.

### Bước 7. Nhận tiền, phân bổ và đối soát

Giao dịch tiền có thể đến từ sao kê ngân hàng, cổng thanh toán, POS hoặc hệ thống thu ngân. ERP cần xác nhận tiền tệ, phí, ngày, mã tham chiếu, người trả và quy tắc **matching** để gán khoản thu vào đúng khách/hóa đơn.

Một khoản tiền có thể thanh toán **nhiều hóa đơn**; một hóa đơn có thể nhận **nhiều lần thanh toán**; và có thể có **khoản trả thừa hoặc không xác định được người trả**. Với tiền khác ngoại tệ hạch toán, phải tính chênh lệch tỷ giá theo chính sách. Phí ngân hàng và chiết khấu thanh toán không mặc nhiên được trừ trực tiếp khỏi công nợ mà cần bút toán, thẩm quyền và phân loại đúng.

**Kết quả:** khoản thu được ghi nhận, phân bổ đúng, công nợ giảm tương ứng và bút toán được đối chiếu. Với khoản chưa phân bổ, hệ thống phải giữ trạng thái rõ ràng, có người xử lý và không báo sai là đã hoàn tất O2C.

### Bước 8. Trả hàng, điều chỉnh và đóng hồ sơ

Trả hàng, giao thiếu, sai giá hoặc hủy dịch vụ là các **nhánh có kiểm soát**, thường liên kết với đơn và hóa đơn gốc. Quy trình phải xác định:

1. Ai được quyền cho phép trả/hủy hoặc điều chỉnh giá.
2. Hàng thực tế có được nhận lại và đạt điều kiện nhập kho không.
3. Chứng từ điều chỉnh doanh thu/thuế/công nợ nào hợp lệ.
4. Khách được hoàn tiền, đối trừ công nợ hay nhận hàng thay thế.
5. Trạng thái cuối của đơn, giao hàng, hóa đơn, khoản thu và khiếu nại.

**Đóng O2C** khi các nghĩa vụ nghiệp vụ, đối soát và công nợ liên quan đã được hoàn tất hoặc có kết luận xử lý được phê duyệt. Không chỉ dựa vào trạng thái “đã giao” của WMS hoặc “đã xuất hóa đơn” của ERP Sales.

## 4. Dòng dữ liệu và vòng đời chứng từ

### 4.1. Mối quan hệ chứng từ cần có

Một mô hình truy vết điển hình:

~~~text
Khách hàng (Customer ID) + Điều kiện bán
                     |
                     v
Đơn bán hàng (Sales Order ID)
                     |
            +--------+---------+
            |                  |
            v                  v
    Giao hàng 1            Giao hàng 2  ... N
    (Delivery ID)          (Delivery ID)
            |                  |
            +--------+---------+
                     |
                     v
            Hóa đơn 1 ... M
            (Invoice ID + dòng)
                     |
             +-------+--------+
             |                |
             v                v
      Phải thu/Hạn nợ    Credit note/Điều chỉnh
             |                |
             +-------+--------+
                     |
                     v
         Thu tiền + phân bổ nhiều–nhiều
                     |
                     v
             Đối soát AR/GL/Bank
~~~

Đây là mô hình logic, không quy định mọi hệ thống phải tạo cùng số lượng chứng từ. Các quan hệ có thể là **một–nhiều hoặc nhiều–nhiều**; cần lưu liên kết ở mức dòng và số lượng/giá trị liên quan để tránh một đơn giao hai lần bị lập hóa đơn trùng.

| Đối tượng | Các trường thiết yếu | Vì sao quan trọng khi triển khai |
|---|---|---|
| **Khách hàng** | ID toàn hệ thống, pháp nhân, tên, địa chỉ, thông tin thuế, điều khoản thanh toán, hạn mức và trạng thái | Tránh trùng hồ sơ, sai người nhận hóa đơn, sai tín dụng hoặc đối chiếu công nợ. |
| **Đơn hàng và dòng đơn** | ID ERP, ID kênh nguồn, mã hàng, đơn vị tính, số lượng, giá, chiết khấu, thuế, kho, ngày giao yêu cầu | Căn cứ cam kết bán và ngăn tạo trùng khi tích hợp. |
| **Phiếu giữ/xuất/giao** | ID giao, dòng đơn tham chiếu, kho, lot/serial, lượng thực xuất/nhận, thời điểm và POD | Phân biệt đã giữ, đã xuất và đã giao; truy nguồn sai lệch số lượng. |
| **Hóa đơn và dòng hóa đơn** | Số/chứng từ, pháp nhân, khách, tham chiếu giao/đơn, giá trị chưa thuế, thuế, tổng tiền, ngày lập và hạn trả | Theo dõi nghĩa vụ chứng từ và tránh xuất trùng/hạch toán trùng. |
| **Công nợ AR** | ID khoản mở, hóa đơn, khách, tiền tệ, số gốc, số còn lại, hạn trả, trạng thái tranh chấp | Aging và phân bổ đúng, kiểm soát hạn mức và thu hồi. |
| **Khoản thu/phân bổ** | ID sao kê/giao dịch, người trả, ngày giá trị, số tiền, phí, FX, hóa đơn được gán và số phân bổ | Đối chiếu ngân hàng, tránh ghi nhận/đối trừ tiền hai lần. |
| **Trả hàng và credit note** | ID RMA/trả hàng, dòng gốc, lượng trả, lý do, tình trạng nhập lại, chứng từ điều chỉnh | Liên kết kho–doanh thu–thuế–AR và hạn chế điều chỉnh không có căn cứ. |
| **Bút toán GL** | ID chứng từ nguồn, ngày hạch toán, kỳ, tài khoản, đơn vị, đối tượng, số tiền và loại tiền | Đối chiếu subledger–GL và truy nguyên giao dịch khi khóa sổ. |

Các đối tượng cần **mã định danh bền vững**, trạng thái và mốc thời gian cập nhật. Nếu kênh nguồn gửi cùng một ID yêu cầu lần nữa, ERP phải có quy tắc nhận diện để không tự tạo hai đơn có cùng ý nghĩa nghiệp vụ.

### 4.2. Không đồng nhất các trạng thái

| Câu hỏi | Trạng thái phải theo dõi riêng |
|---|---|
| Đơn đã được chấp nhận chưa? | Draft, pending approval, confirmed, rejected, cancelled… |
| Đã sẵn sàng giao chưa? | Chờ tồn, đã giữ hàng, soạn hàng, giao một phần, giao đủ… |
| Hàng đã được khách nhận chưa? | Đã xuất, đang vận chuyển, đã nhận, giao thất bại, đang trả… |
| Đã lập hóa đơn chưa? | Chưa lập, lập một phần, đã lập đủ, có điều chỉnh… |
| Đã đến hạn/thu đủ tiền chưa? | Chưa đến hạn, quá hạn, đã thu một phần, có khoản thu chưa phân bổ, đã tất toán… |
| Hạch toán đã kiểm tra xong chưa? | Chưa ghi sổ, đã ghi sổ, chờ đối soát, đã đối soát, bị đảo/điều chỉnh… |

Một đơn có thể **giao đủ nhưng chưa thu đủ**, hoặc **thu đủ nhưng chưa giao** khi khách đặt cọc trước. Không dùng một trường trạng thái “DONE” thay thế mọi lớp nghiệp vụ.

### 4.3. Các bất biến dữ liệu và đối chiếu

Để kiểm soát vòng đời, hệ thống nên có các quy tắc kiểm tra được:

- **Đơn đã xác nhận:** số lượng được xác nhận phải được phân biệt với lượng hủy hợp lệ, lượng còn chờ thực hiện và lượng đã giao. Hàng trả không tự làm sống lại nghĩa vụ giao mới nếu không có quy trình thay thế.
- **Giao hàng:** lượng giao/nhận, lượng trả, lượng xuất từ kho và lượng còn nằm trên đường phải được đối chiếu theo quy trình vật lý và chính sách hạch toán.
- **Hóa đơn:** lượng/giá trị được phép lập theo nguồn tham chiếu không vượt điều kiện đã duyệt; kiểm soát trùng chứng từ khi chạy lại tích hợp.
- **Công nợ:** phải thu gốc và các khoản tăng hợp lệ trừ đi tiền đã **phân bổ**, credit note và giảm nợ hợp lệ bằng số dư còn mở theo từng chứng từ. Khoản thu chưa phân bổ được theo dõi riêng; không trừ trực tiếp nếu chưa có bút toán tương ứng.
- **Sổ cái:** tổng hợp AR subledger, kho, doanh thu, thuế và tiền phải được đối chiếu với GL theo kỳ, pháp nhân và tài khoản; chênh lệch phải có danh sách và chủ xử lý.

Không áp các công thức đơn giản hóa lên dữ liệu có ngoại lệ như giao vượt, giao thay thế, chuyển chi nhánh, bù trừ liên công ty, ngoại tệ hoặc phí thanh toán. Mọi công thức quản trị phải có **phạm vi, đơn vị tính, thời điểm chốt và quy tắc loại trừ**.

## 5. Ví dụ số học xuyên suốt một đơn hàng

Để nối **số lượng vật lý – doanh thu – giá vốn – công nợ – tiền**, xét một tình huống học tập B2B:

**Giả định:**

- Doanh nghiệp bán một loại hàng hóa; đơn SO-101 gồm **100 sản phẩm** với giá bán chưa thuế **2.000.000 VND/sản phẩm**, đơn giá vốn **1.200.000 VND/sản phẩm**.
- **Thuế gián thu giả định 10%** chỉ để minh họa phép tính; thuế suất, thời điểm lập chứng từ và cách xử lý thực tế phải theo quy định áp dụng.
- Khách mua chịu, điều khoản cho phép giao một phần và lập hai hóa đơn tương ứng. Đơn giá không thay đổi.
- Doanh thu và giá vốn trong ví dụ được ghi nhận tương ứng từng phần giao sau khi đủ điều kiện chuyển giao theo chính sách kế toán giả định. Không có phí vận chuyển, chênh lệch tỷ giá, chiết khấu hay khấu trừ thuế khác.
- Một phần hàng ở chuyến thứ hai được chấp thuận trả và **đạt điều kiện nhập kho lại theo giá vốn ban đầu**.

### 5.1. Diễn biến nghiệp vụ

| Sự kiện | Số lượng và giá trị | Chứng từ, kết quả |
|---|---|---|
| **1. Xác nhận đơn SO-101** | 100 × 2.000.000 = **200.000.000 VND** chưa thuế; tổng dự kiến gồm thuế **220.000.000 VND** | Đơn được phê duyệt; chưa mặc định ghi doanh thu chỉ vì đã xác nhận đơn. |
| **2. Giao chuyến 1** | Giao 60 sản phẩm | Delivery D1; khi đủ điều kiện hạch toán: giá vốn 60 × 1.200.000 = **72.000.000 VND**. |
| **3. Lập hóa đơn I1** | Tiền hàng 120.000.000; thuế 12.000.000; **phải thu 132.000.000 VND** | I1 tham chiếu D1/SO-101; ghi nhận doanh thu và AR theo chính sách. |
| **4. Giao chuyến 2** | Giao nốt 40 sản phẩm | Delivery D2; giá vốn **48.000.000 VND** khi đủ điều kiện. |
| **5. Lập hóa đơn I2** | Tiền hàng 80.000.000; thuế 8.000.000; **phải thu 88.000.000 VND** | I2 tham chiếu D2/SO-101. |
| **6. Thu tiền lần đầu** | Ngân hàng nhận 130.000.000 cho I1 và 80.000.000 cho I2 | Phân bổ 210.000.000; còn I1 **2.000.000**, I2 **8.000.000**. |
| **7. Nhận trả 2 sản phẩm của D2** | Tiền hàng trả 4.000.000; thuế điều chỉnh 400.000; credit note **4.400.000 VND** | RMA, phiếu nhập trả nếu đủ điều kiện, credit note gắn I2; I2 còn **3.600.000 VND**. |
| **8. Thu nốt tiền** | Khách trả 2.000.000 cho I1 và 3.600.000 cho I2 | Phân bổ **5.600.000 VND**; hai hóa đơn hết khoản còn mở. |

### 5.2. Đối chiếu số lượng

\[
\begin{aligned}
\text{Đã giao gộp} &= 60+40=100\text{ sản phẩm},\\
\text{Đã trả và được chấp nhận} &= 2\text{ sản phẩm},\\
\text{Số lượng bán ròng} &=100-2=98\text{ sản phẩm}.
\end{aligned}
\]

Hàng trả là sự kiện sau giao; trong ví dụ đơn đã thực hiện đủ 100 sản phẩm rồi phát sinh trả 2 sản phẩm. ERP phải giữ cả **lịch sử 100 đã giao** và **2 đã trả**, không sửa âm thầm số giao gốc thành 98. Nếu trả hàng dẫn đến yêu cầu giao thay thế, tạo luồng thực hiện riêng có tham chiếu.

### 5.3. Đối chiếu hóa đơn, công nợ và dòng tiền

| Khoản | Giá trị (VND) |
|---|---:|
| Hóa đơn I1 | 132.000.000 |
| Hóa đơn I2 | 88.000.000 |
| **Tổng hóa đơn** | **220.000.000** |
| Trừ credit note cho 2 sản phẩm trả | −4.400.000 |
| **Khoản phải thu ròng cần thu** | **215.600.000** |
| Thu đã phân bổ đợt đầu (130 + 80 triệu) | −210.000.000 |
| **Còn phải thu trước lần thanh toán cuối** | **5.600.000** |
| Thu đã phân bổ đợt cuối | −5.600.000 |
| **Còn phải thu cuối kỳ cho I1 và I2** | **0** |

Tổng tiền khách đã thanh toán là **215.600.000 VND**; trong ví dụ không có khoản thu chưa phân bổ. Nếu ngân hàng báo tiền về 215.600.000 nhưng ERP chỉ phân bổ 210.000.000, công nợ trên AR chưa thể coi là đã đối soát; phải xác minh khoản 5.600.000 còn lại trước khi tất toán.

### 5.4. Đối chiếu doanh thu, thuế và giá vốn

| Khoản | Phép tính | Giá trị (VND) |
|---|---|---:|
| Doanh thu trước trả hàng, chưa thuế | 100 × 2.000.000 | 200.000.000 |
| Giảm doanh thu do trả 2 sản phẩm | 2 × 2.000.000 | −4.000.000 |
| **Doanh thu ròng minh họa** | 200.000.000 − 4.000.000 | **196.000.000** |
| Thuế đầu ra giả định ròng | 20.000.000 − 400.000 | **19.600.000** |
| Giá vốn 100 sản phẩm đã giao | 100 × 1.200.000 | 120.000.000 |
| Giá vốn được hoàn nhập do 2 sản phẩm đủ điều kiện nhập trả | 2 × 1.200.000 | −2.400.000 |
| **Giá vốn ròng minh họa** | 120.000.000 − 2.400.000 | **117.600.000** |
| **Lãi gộp minh họa** | 196.000.000 − 117.600.000 | **78.400.000** |

Tổng phải thu ròng **215.600.000 = doanh thu ròng 196.000.000 + thuế minh họa 19.600.000**. **Lãi gộp không bằng tiền thu**, bởi tiền thu bao gồm thuế, còn lãi gộp trừ giá vốn và chưa tính các chi phí khác. Nếu hàng trả hỏng và không được nhập kho, cách xử lý tồn/giá vốn hoặc chi phí hủy phải thay đổi theo nghiệp vụ thực tế.

### 5.5. Phác họa bút toán để kiểm tra luồng

Các dòng dưới đây là **minh họa cấu trúc hạch toán**, không phải sơ đồ tài khoản bắt buộc của một quốc gia hay hướng dẫn kê khai thuế. Thời điểm hạch toán, tài khoản, chứng từ và điều kiện doanh thu phải được bộ phận kế toán phê duyệt:

~~~text
Khi chuyển giao 60 sản phẩm và đủ điều kiện ghi nhận:
  Nợ Giá vốn hàng bán                         72.000.000
    Có Hàng tồn kho                                       72.000.000
  Nợ Phải thu khách hàng                      132.000.000
    Có Doanh thu                                         120.000.000
    Có Thuế đầu ra giả định                              12.000.000

Khi chuyển giao 40 sản phẩm còn lại:
  Nợ Giá vốn hàng bán                         48.000.000
    Có Hàng tồn kho                                       48.000.000
  Nợ Phải thu khách hàng                       88.000.000
    Có Doanh thu                                          80.000.000
    Có Thuế đầu ra giả định                               8.000.000

Khi phân bổ 210.000.000 VND tiền về tài khoản:
  Nợ Tiền gửi ngân hàng                       210.000.000
    Có Phải thu khách hàng                               210.000.000

Khi ghi nhận giảm giá trị cho 2 sản phẩm trả:
  Nợ Giảm trừ doanh thu                        4.000.000
  Nợ Điều chỉnh thuế đầu ra giả định             400.000
    Có Phải thu khách hàng                                 4.400.000
  Nợ Hàng tồn kho                               2.400.000
    Có Giá vốn hàng bán                                    2.400.000

Khi phân bổ 5.600.000 VND tiền còn lại:
  Nợ Tiền gửi ngân hàng                         5.600.000
    Có Phải thu khách hàng                                 5.600.000
~~~

Trong hệ thống thực tế, có thể cần tài khoản trung gian (*goods issued not invoiced*, doanh thu chưa thực hiện, tiền khách ứng trước…), và bút toán xuất kho/doanh thu có thể khác thời điểm. Quy tắc được chọn phải duy trì đối soát giữa **tồn kho, giao hàng, hóa đơn, AR và GL**, không tạo doanh thu hai lần khi hóa đơn được phát hành lại hoặc giao hàng được cập nhật muộn.

## 6. Các ngoại lệ phải được thiết kế ngay từ fit-gap

Các tình huống “không đi theo đường thẳng” chiếm phần lớn công xử lý sau go-live. Với mỗi ngoại lệ, cần chỉ rõ **chủ quyết định, trạng thái, kiểm soát, chứng từ và tiêu chí kết thúc**.

| Ngoại lệ | Quyết định thiết kế chính | Kiểm soát và đối soát cần có |
|---|---|---|
| **Khách thiếu thông tin hoặc vượt hạn mức** | Có giữ đơn, yêu cầu thanh toán trước hoặc cho phép phê duyệt ngoại lệ không? | Phân quyền chấp nhận rủi ro tín dụng; lưu lý do, hạn hiệu lực, người duyệt. |
| **Thiếu hàng hoặc giao nhiều chuyến** | Có cho phép backorder, chuyển kho, giao một phần và cập nhật ngày cam kết không? | Theo dõi lượng đặt, đã giữ, đã giao, còn mở, đã hủy; ngăn lập trùng hóa đơn. |
| **Khách đổi số lượng/giá sau xác nhận** | Sửa đơn, thêm dòng điều chỉnh hay lập đơn thay thế? | Version, lịch sử giá, tác động thuế, tín dụng, tồn và thông báo khách. |
| **Giao thiếu/giao lỗi/khách từ chối nhận** | Ghi nhận trạng thái POD, xác nhận xuất thực tế, giao lại hoặc nhập trả thế nào? | Truy vết chuyến giao, lượng giao thành công, lượng chênh kho và tranh chấp hóa đơn. |
| **API gửi lại cùng đơn nhiều lần** | Cơ chế idempotency và xử lý sự kiện trùng? | Khóa nghiệp vụ duy nhất theo nguồn; log request/response; retry an toàn. |
| **Hóa đơn sai giá/thuế/số lượng** | Lập chứng từ điều chỉnh/thay thế theo quy định hay sửa trạng thái nháp? | Liên kết hóa đơn gốc, phê duyệt điều chỉnh và sổ AR/GL cập nhật đúng. |
| **Nhận tiền thiếu/thừa hoặc không rõ tham chiếu** | Giữ ở khoản chưa phân bổ, đối trừ, hoàn tiền hay xử lý phí? | Đối soát ngân hàng, quyền phân bổ/sửa đối trừ, nhật ký và xác nhận khách. |
| **Trả hàng/đổi hàng và hàng hỏng** | Ai duyệt RMA, nhập lại hay loại bỏ hàng; hoàn tiền hay giao thay thế? | Kiểm định chất lượng, thuế/chứng từ giảm trừ, AR, tồn và giá vốn nhất quán. |
| **Đơn đa tiền tệ và chênh lệch tỷ giá** | Khóa tỷ giá khi nào và ghi nhận chênh lệch lúc thu/đánh giá lại ra sao? | Chính sách kế toán, ngày giá trị, tiền tệ chứng từ và tỷ giá được lưu. |
| **Khách tranh chấp công nợ/khó đòi** | Tạm dừng nhắc nợ, làm credit note hay xử lý dự phòng/xóa nợ? | Thẩm quyền, hồ sơ sự cố, phân loại khoản mở và điều kiện khóa sổ. |

**Quy tắc quản trị quan trọng:** xử lý ngoại lệ không được bỏ qua nguyên tắc phân tách nhiệm vụ (*Segregation of Duties – SoD*). Chẳng hạn, người tự tăng hạn mức tín dụng hoặc sửa thông tin tài khoản nhận tiền không nên đồng thời tự phê duyệt toàn bộ giao dịch nhạy cảm nếu chính sách doanh nghiệp quy định kiểm soát độc lập.

## 7. Quy trình xuyên phòng ban: ai quyết định và ai thực hiện?

Một ma trận trách nhiệm tham khảo cho thiết kế O2C:

| Bước/đối tượng | Bán hàng/Chủ quy trình | Tín dụng/Kế toán công nợ | Kho/Giao nhận | Kế toán doanh thu/GL | IT/Đối tác triển khai |
|---|---|---|---|---|---|
| Tiếp nhận và xác nhận điều kiện đơn | Chủ quy trình chốt quy tắc bán | Tham vấn điều kiện tín dụng | Tham vấn ngày giao và ATP | Tham vấn thông tin hóa đơn | Cấu hình và tích hợp theo quyết định. |
| Credit hold/ngoại lệ tín dụng | Đề xuất hoặc nhận thông báo | Cấp được ủy quyền phê duyệt | Chỉ xuất khi điều kiện được thỏa | Theo dõi tác động công nợ | Thực thi kiểm soát và lưu audit log. |
| Giữ tồn, pick/pack, giao hàng | Xác nhận ưu tiên giao | Nhận tác động hạn mức | Chủ thực hiện nghiệp vụ kho/giao | Kiểm tra điều kiện ảnh hưởng kế toán | Bảo đảm liên kết chứng từ và thông điệp. |
| Hóa đơn và doanh thu | Xác minh giá, khách và điều khoản | Theo dõi phải thu và điều chỉnh | Cung cấp giao/nhận thực tế | Chủ sở hữu quy tắc hạch toán theo thẩm quyền | Thiết kế bút toán và tích hợp hóa đơn theo phê duyệt. |
| Thu tiền và đối soát | Hỗ trợ xác minh thanh toán/tranh chấp | Theo dõi, phân bổ khoản thu | Cung cấp thông tin giao khi có tranh chấp | Xác nhận sổ tiền, AR và GL | Tích hợp sao kê, quy tắc matching và kiểm soát sửa. |
| Trả hàng và credit note | Chấp nhận điều kiện thương mại theo quyền | Đối trừ công nợ | Kiểm tra và nhập/loại hàng | Phê duyệt chứng từ/bút toán kế toán | Liên kết dòng trả, hóa đơn và kho; kiểm thử. |

Đây là **ma trận tham khảo**, không phải RACI quyết định chính thức: doanh nghiệp phải gán một người **Accountable (A)** đủ thẩm quyền cho **từng quyết định cụ thể**. Ví dụ, chủ quy trình bán hàng có thể chốt nghiệp vụ giao một phần nhưng không được tự quyết tiêu chí ghi nhận doanh thu hoặc miễn kiểm soát tín dụng. Đối tác triển khai thường **chuẩn bị giải pháp và thực hiện cấu hình**, không tự thay doanh nghiệp phê duyệt chính sách thương mại, dữ liệu hay kế toán.

### Điểm bàn giao giữa các bộ phận

Mỗi điểm bàn giao cần đủ thông tin để bộ phận kế tiếp hành động:

1. **Bán hàng → Kho:** đơn đã xác nhận, ngày giao cam kết, lượng được phép xuất, điều kiện giữ đơn và người liên hệ nhận.
2. **Kho/Giao nhận → Billing/Kế toán:** lượng thực xuất/giao, trạng thái POD, ngày chuyển giao phù hợp, mã chứng từ, thông tin hàng trả.
3. **Billing → AR:** hóa đơn hợp lệ, khách pháp lý, ngày đến hạn, giá trị, tiền tệ, thuế và điều chỉnh.
4. **Ngân hàng/Thu ngân → AR:** số tiền đã xác thực, người trả, tham chiếu, ngày giá trị và trạng thái phân bổ.
5. **AR → Bán hàng/Quản trị tín dụng:** nợ quá hạn, khoản tranh chấp và trạng thái hạn mức, không công bố dữ liệu vượt quyền.

Nếu một bước thiếu dữ liệu, quy trình phải có **hàng đợi ngoại lệ và người xử lý**, thay vì ghi giá trị mặc định không có căn cứ.

## 8. Tích hợp hệ thống: chống trùng, chống mất và xử lý chậm

O2C thường là chuỗi hệ thống với thời điểm xử lý khác nhau. Một kênh bán có thể gửi đơn qua API; WMS xử lý hàng theo ca; hãng vận chuyển gửi POD muộn; ngân hàng cung cấp sao kê theo lô. Không được giả định tất cả cập nhật trong cùng một giao dịch cơ sở dữ liệu.

### 8.1. Thiết kế hợp đồng tích hợp

Mỗi interface trong danh mục tích hợp cần xác định:

- **Nguồn và đích**, chủ sở hữu hệ thống, luồng phát sinh và chiều phản hồi.
- **Trigger và thời điểm:** đơn được xác nhận, xuất kho, giao thành công, phát hành hóa đơn, nhận giao dịch tiền; thời điểm thực tế và thời điểm nhận thông điệp.
- **Mã định danh và tương quan:** ID đơn nguồn, ID ERP, ID shipment, invoice, payment, dòng tham chiếu, mã sự kiện duy nhất.
- **Cấu trúc và quy tắc dữ liệu:** đơn vị tính, tiền tệ, số thập phân, múi giờ, trạng thái, yêu cầu bắt buộc, version schema.
- **Xử lý lỗi:** lỗi dữ liệu cần sửa, lỗi tạm thời được retry, phản hồi đã xử lý, hàng đợi lỗi và cơ chế nạp lại an toàn.
- **Phi chức năng:** tải dự kiến, thời gian trễ chấp nhận, giám sát, cảnh báo, lưu vết, bảo mật và phân quyền truy cập.
- **Đối soát:** tần suất, trường khóa, số lượng/giá trị, báo cáo lệch và người phụ trách.

### 8.2. Retry phải an toàn

Giả sử kênh bán gửi SO-101 và không nhận được phản hồi vì kết nối bị ngắt, dù ERP đã tạo đơn. Nếu kênh gửi lại, ERP **không được tạo đơn thứ hai**. Cơ chế triển khai có thể dùng khóa *idempotency* theo hệ thống nguồn, mã yêu cầu và loại nghiệp vụ, kết hợp kiểm tra trạng thái xử lý. Tương tự, thông điệp thanh toán có ID ngân hàng duy nhất phải được xử lý để không hạch toán trùng.

Lưu ý: **“nhận thông điệp thành công” không đồng nghĩa “ghi nhận nghiệp vụ thành công”**. Cần phản hồi mã xử lý, trạng thái đối tượng đích và tham chiếu lỗi có thể tra cứu. Đối với hệ thống bất đồng bộ, phải có cơ chế cập nhật trạng thái sau khi xử lý và công cụ kiểm tra thông điệp trễ.

### 8.3. Đối soát ở từng ranh giới

| Ranh giới | So sánh thường dùng | Nếu lệch thì kiểm tra |
|---|---|---|
| Kênh bán → ERP | Số đơn, mã nguồn/ERP, trạng thái, tổng giá trị theo thời điểm chốt | Gửi trùng, lỗi mapping, khách/mã hàng không tồn tại, thông điệp chưa xử lý. |
| ERP → WMS/TMS | Lệnh giao, lượng yêu cầu/giữ/xuất/nhận, POD | Hàng thiếu, đổi kho, giao một phần, sự kiện trễ, đơn bị hủy sau khi đã giao lệnh. |
| Giao hàng → Billing | Dòng đủ điều kiện lập hóa đơn, số lượng, đơn giá, thuế, chứng từ điều chỉnh | Chưa lập hóa đơn, lập trùng, khác giá, khác điều kiện chuyển giao. |
| Billing → AR/GL | Hóa đơn, credit note, số phải thu, doanh thu/thuế theo kỳ | Chưa hạch toán, kỳ khóa, tài khoản sai, lệch pháp nhân/tiền tệ. |
| Ngân hàng → AR/GL | Sao kê/transaction ID, tiền đã nhận, phí, tiền phân bổ, số dư | Khoản thu chưa phân bổ, ghi trùng, phí/FX, giao dịch đang chờ xác thực. |

Phải thống nhất **cut-off** (mốc giờ/ngày chốt), trạng thái sự kiện đang bay (*in flight*) và phạm vi dữ liệu ở hai hệ thống. Một chênh lệch tạm thời do truyền chậm có cách xử lý khác với sai lệch thật; cả hai đều cần được theo dõi đến khi đóng.

## 9. Phân tích fit-gap để thiết kế O2C trong ERP

Triển khai O2C bắt đầu bằng việc ghi **quy trình hiện trạng (as-is)**, xác định **quy trình mục tiêu (to-be)** rồi chọn cách xử lý chênh lệch giữa yêu cầu và khả năng ERP. Không nên tự động tùy biến hệ thống để giữ nguyên mọi thao tác thủ công.

### Các câu hỏi khảo sát cần trả lời

| Nhóm | Câu hỏi quan trọng | Deliverable liên quan |
|---|---|---|
| **Kênh bán/đơn hàng** | Đơn đến từ đâu? Cách định giá, chiết khấu, hủy/sửa, phê duyệt và chống trùng là gì? | Sơ đồ as-is/to-be, danh mục yêu cầu, ma trận điều kiện thương mại. |
| **Khách hàng/tín dụng** | Ai tạo và sở hữu dữ liệu khách? Tính hạn mức, xử lý quá hạn, ngoại lệ ra sao? | Data dictionary khách, ma trận quyền và quy tắc credit hold. |
| **Fulfillment** | Tồn được giữ khi nào? Giao thiếu/đổi kho, lô/serial, POD và giao thay thế xử lý thế nào? | Quy trình kho/giao, mapping WMS/TMS và các trạng thái. |
| **Hóa đơn/doanh thu** | Chứng từ lập khi nào, ghép chuyến giao ra sao, doanh thu/thuế tính theo quy tắc nào? | Thiết kế billing, chính sách kế toán và ma trận bút toán. |
| **Công nợ/thanh toán** | Thanh toán theo khách hay từng hóa đơn? Xử lý trả thiếu/thừa, chiết khấu thanh toán và tranh chấp thế nào? | Quy tắc AR, matching sao kê và biểu mẫu đối soát. |
| **Trả hàng/điều chỉnh** | Ai duyệt, hàng nhập lại hay hủy, credit note/hoàn tiền đi luồng nào? | RMA, ma trận kiểm soát và đặc tả bút toán điều chỉnh. |
| **Báo cáo/kiểm soát** | Cần báo cáo doanh thu, phải thu, giao đúng hạn, lỗi tích hợp theo cấp nào? | KPI, đối soát nguồn–đích, phân quyền và audit trail. |

### Ví dụ một quyết định fit-gap

**Hiện trạng:** nhân viên bán hàng có thể nhập lại đơn lỗi bằng tay mà không kiểm tra mã đơn kênh nguồn. Cách này “nhanh” nhưng tạo đơn trùng khi API chậm.

**Yêu cầu mục tiêu:** mỗi yêu cầu đặt hàng hợp lệ chỉ tạo một đơn ERP có trạng thái và mã truy vết; gửi lại cùng yêu cầu trả về kết quả cũ hoặc trạng thái đang xử lý.

**Phương án:** dùng khóa yêu cầu từ kênh nguồn và cơ chế idempotency của nền tảng tích hợp; chỉ mở tính năng xử lý thủ công cho người được phân quyền với nhật ký và kiểm tra trùng. Nếu tính năng tiêu chuẩn ERP đã có, ưu tiên cấu hình theo khả năng sẵn có; nếu phải phát triển bổ sung, nêu tác động bảo trì, test và chi phí trong fit-gap log.

**Người chốt:** chủ quy trình chấp nhận trải nghiệm bán và ngoại lệ; kiến trúc IT chốt thiết kế tích hợp theo quyền hạn; an toàn thông tin xem xét kiểm soát; đối tác chuẩn bị phương án và bằng chứng. Nếu một quyết định vượt phạm vi/budget đã duyệt, đi qua cơ chế thay đổi được ủy quyền.

## 10. Thiết kế quyền và kiểm soát O2C

ERP lưu dữ liệu giá, hạn mức, thuế, tài khoản khách hàng và dòng tiền. Vì vậy quy trình phải quản trị quyền ở cả **chức năng** và **dữ liệu**.

| Rủi ro | Kiểm soát gợi ý | Cách kiểm thử |
|---|---|---|
| Sửa đơn giá/chiết khấu trái phép | Phân quyền theo vai trò; ngưỡng duyệt; log giá trước/sau | Người bán không đủ quyền thử áp dụng chiết khấu vượt ngưỡng; hệ thống chặn/chuyển duyệt. |
| Giao hàng khi tín dụng bị giữ | Kiểm tra credit hold ở bước giải phóng hàng và ghi nhận ngoại lệ | Đơn quá hạn mức thử tạo picking/goods issue; kiểm tra chặn và luồng duyệt hợp lệ. |
| Xuất hóa đơn nhiều lần từ một lượt giao | Khóa tham chiếu giao/dòng đã được lập hóa đơn; kiểm tra trùng | Gửi lại sự kiện giao/hóa đơn; kiểm tra chỉ có một nghĩa vụ hợp lệ. |
| Sửa chứng từ sau khi khóa kỳ | Cơ chế khóa kỳ, chứng từ điều chỉnh/đảo có dấu vết | Người dùng thường không sửa trực tiếp hóa đơn hoặc bút toán đã khóa. |
| Thu tiền bị ghi nhận trùng | ID giao dịch thanh toán duy nhất, đối soát sao kê và quyền phân bổ | Nhận lại cùng giao dịch ngân hàng; kiểm tra số dư không đổi sau xử lý lặp. |
| Tạo credit note/hoàn tiền sai | Phê duyệt độc lập theo hạn mức; liên kết hóa đơn và chứng cứ RMA | Người không có quyền thử duyệt hoàn tiền hoặc ghi giảm công nợ. |
| Sửa tài khoản ngân hàng/thông tin khách trái phép | Quy trình xác minh thay đổi, phân quyền và nhật ký kiểm toán | Thử thay thông tin nhạy cảm thiếu phê duyệt; xác minh cảnh báo và log. |
| Lộ dữ liệu khách hàng trong log/báo cáo | Quyền theo vai trò, bảo vệ thông tin cá nhân và giới hạn dữ liệu môi trường test | Kiểm tra user/đối tác chỉ xem dữ liệu đúng phạm vi; log không hiển thị bí mật. |

Kiểm soát quan trọng phải được **xác nhận bởi chủ nghiệp vụ và bộ phận kiểm soát/bảo mật đủ thẩm quyền**, không chỉ dựa trên danh sách quyền do đối tác cấu hình. Trong giai đoạn UAT cần chạy cả tình huống người có quyền và **người không đủ quyền**.

## 11. Triển khai và kiểm thử O2C xuyên suốt

### 11.1. Các deliverable triển khai

| Giai đoạn | Đầu ra cần tạo | Cổng/tiêu chí xác nhận |
|---|---|---|
| **Khảo sát và fit-gap** | Bản đồ O2C as-is/to-be, ranh giới hệ thống, yêu cầu có ID, ngoại lệ và danh mục gap | Chủ quy trình xác nhận luồng và quyết định xử lý chênh lệch trọng yếu. |
| **Thiết kế giải pháp** | Quy tắc trạng thái đơn/giao/hóa đơn/AR; mapping dữ liệu; ma trận quyền; thiết kế tích hợp; bút toán và đối soát | Truy vết yêu cầu → thiết kế; IT, dữ liệu, nghiệp vụ, kế toán/bảo mật xác nhận đúng phạm vi. |
| **Cấu hình và tích hợp** | Quy tắc giá/tín dụng, ATP, fulfillment, billing, AR; API, hàng đợi, monitor, unit/SIT evidence | Dòng chứng từ chạy được, xử lý retry/lỗi, kết quả kỹ thuật có bằng chứng. |
| **Chuyển đổi dữ liệu** | Dữ liệu khách/mã hàng/giá, đơn mở, giao chưa lập hóa đơn, AR mở, số dư và dữ liệu tham chiếu | Chủ dữ liệu và kế toán đối soát về số lượng, giá trị, trạng thái và kỳ chốt. |
| **UAT liên phòng ban** | Bộ ca đầu cuối, người dùng các bộ phận tham gia, defect log và kết quả chạy lại | Các ca trọng yếu đạt, lỗi chặn được xử lý hoặc có quyết định hợp lệ theo cổng. |
| **Cutover và go-live** | Runbook, lịch đóng đơn/xuất hàng, quy tắc xử lý giao dịch đang bay, đối soát ban đầu, rollback | Có xác nhận sẵn sàng của bán hàng, kho, kế toán, IT và người có thẩm quyền go/no-go. |
| **Hypercare và bàn giao** | Dashboard, báo cáo đối soát, danh sách lỗi tồn, quy trình xử lý ticket, runbook vận hành | Đội tiếp nhận có quyền/năng lực; KPI và lỗi đạt điều kiện đóng theo thỏa thuận. |

### 11.2. Bộ ca SIT/UAT tối thiểu theo rủi ro

| Mã | Tình huống | Kỳ vọng và bằng chứng |
|---|---|---|
| **O2C-01** | Đơn bán chịu bình thường, đủ tồn, giao đủ, lập hóa đơn, thu đủ | Một chuỗi ID liên kết; lượng, tiền, thuế, giá vốn, AR/GL và ngân hàng đối chiếu được. |
| **O2C-02** | Khách vượt hạn mức hoặc đang nợ quá hạn | Đơn bị giữ đúng chính sách; không giao khi chưa được duyệt; lưu lịch sử phê duyệt. |
| **O2C-03** | Đơn 100 sản phẩm giao 60 + 40, hai hóa đơn | Không tạo hóa đơn cho lượng chưa đủ điều kiện; không giao/lập trùng; trạng thái từng chuyến rõ. |
| **O2C-04** | Kênh bán gửi trùng cùng một yêu cầu qua API | Chỉ một đơn nghiệp vụ được tạo; phản hồi trạng thái và mã tham chiếu nhất quán. |
| **O2C-05** | POD chậm, giao lỗi hoặc khách chỉ nhận một phần | Không tự báo đã nhận đủ; hàng đang vận chuyển và phần bị từ chối có người xử lý. |
| **O2C-06** | Đơn thay đổi giá/hủy một phần sau xác nhận | Phân quyền và dấu vết thay đổi; tồn, hóa đơn và tín dụng điều chỉnh đúng. |
| **O2C-07** | Khách trả hàng sau hóa đơn và được lập credit note | Số lượng trả, kho, doanh thu/thuế, AR và giá vốn phù hợp loại trả hàng. |
| **O2C-08** | Nhận một khoản tiền thanh toán nhiều hóa đơn | Bảng phân bổ chính xác; khoản chưa phân bổ có trạng thái riêng. |
| **O2C-09** | Nhận thiếu, thừa, ngoại tệ hoặc sai tham chiếu | Không đóng công nợ sai; khoản chờ, phí/FX và ngoại lệ theo chính sách. |
| **O2C-10** | Kỳ kế toán đã khóa, nhận chứng từ muộn | Xử lý kỳ và chứng từ điều chỉnh đúng quy tắc, không ghi trực tiếp trái quyền. |
| **O2C-11** | User không đủ quyền thử tăng hạn mức, sửa giá, duyệt credit note | Bị chặn hoặc chuyển duyệt đúng cấp, có audit log. |
| **O2C-12** | Lỗi tích hợp rồi retry/khởi động lại, chạy đối soát sau đó | Không mất/trùng dữ liệu; hàng đợi lỗi được xử lý và báo cáo lệch có thể truy nguyên. |

Trong UAT, cần **người dùng thật từ các phòng ban** thực hiện và xác nhận theo quyền hạn: bán hàng, kho/giao nhận, kế toán bán hàng, AR/ngân quỹ, IT và kiểm soát. Đối tác có thể điều phối/chạy test kỹ thuật nhưng không tự thay chủ quy trình nghiệm thu nghiệp vụ. Mỗi test case phải có **bản thiết kế/phiên bản, dữ liệu đầu vào, bước, kết quả mong đợi, kết quả thực tế, bằng chứng, người chạy và người chấp nhận**.

### 11.3. Tiêu chí chấp nhận đầu cuối

Một tiêu chí như “luồng bán hàng hoạt động ổn định” là quá mơ hồ. Có thể viết:

> “Với tập đơn kiểm thử O2C đã được phê duyệt và môi trường UAT xác định, các ca trọng yếu về giao đủ, giao một phần, giữ tín dụng, tạo hóa đơn, trả hàng, thu tiền nhiều lần và đối soát AR/GL đều có kết quả đạt; không còn lỗi mức chặn theo quy ước dự án; mọi chứng từ có liên kết nguồn–đích và báo cáo đối soát lượng/giá trị theo tiêu chí được chủ quy trình, chủ dữ liệu và kế toán ký chấp thuận.”

Tỷ lệ pass, ngưỡng lỗi và yêu cầu hiệu năng phải đặt **trước khi kiểm thử**, định nghĩa cách xử lý ca chưa chạy, bị chặn và chạy lại. Không tùy tiện loại ca lỗi khỏi mẫu số để đạt chỉ tiêu.

## 12. Di chuyển dữ liệu và cutover không làm đứt O2C

Đây là một rủi ro đặc biệt khi doanh nghiệp thay ERP giữa lúc còn **đơn chưa giao, hàng đã giao chưa lập hóa đơn, hóa đơn chưa thu, khoản thu chưa phân bổ và yêu cầu trả hàng chưa đóng**.

### 12.1. Phân loại trạng thái chuyển đổi

| Nhóm chuyển đổi | Ví dụ | Điểm cần đối soát |
|---|---|---|
| **Master data** | Khách hàng, hàng hóa, đơn vị tính, giá, địa chỉ, điều khoản thanh toán | Mã nguồn–đích, dữ liệu trùng, trường bắt buộc, tình trạng hoạt động và quy tắc hợp nhất. |
| **Đơn mở** | Đơn đã xác nhận nhưng chưa giao hoặc giao một phần | Phần chưa giao, lượng đã giữ, hạn mức và quyết định đơn nào tiếp tục ở ERP mới. |
| **Giao hàng chưa lập hóa đơn** | Hàng đã giao nhưng chưa billing theo quy trình | Trạng thái bàn giao, số lượng, giá trị và trách nhiệm lập hóa đơn sau cutover. |
| **Hóa đơn/credit note mở** | Chứng từ còn phải thu hoặc chưa đối trừ | Số dư AR theo khách, chứng từ, ngày đến hạn, loại tiền, thuế/điều chỉnh và kỳ. |
| **Khoản thu chưa phân bổ** | Tiền đã về trước cutover nhưng thiếu mã hóa đơn | Số dư nhận tiền, khoản chưa phân bổ, chứng cứ ngân hàng, tránh thu trùng. |
| **Trả hàng/RMA đang xử lý** | Khách đã gửi trả nhưng kho chưa nhận hoặc kế toán chưa điều chỉnh | Liên kết chứng từ gốc, trạng thái tồn và hướng xử lý trong hệ thống mới. |
| **Bảng tồn/GL liên quan** | Giá trị kho, công nợ, doanh thu/chứng từ chưa hạch toán | Đối soát số dư và xử lý giao dịch đang bay tại mốc chuyển. |

**Nguyên tắc chống cộng trùng:** nếu số dư AR mở đã được đưa sang hệ thống mới như **opening balance hoặc chứng từ mở**, không đồng thời tạo lại đầy đủ bút toán doanh thu/AR cho chính giao dịch đó nếu như vậy sẽ ghi nhận hai lần. Phương pháp nhập số dư, chi tiết công nợ và liên kết GL phải do tài chính/kế toán phê duyệt, có thử đối soát.

### 12.2. Điểm khóa giao dịch và xử lý “in-flight”

Một runbook cutover cần nêu:

1. Thời điểm ngừng tạo/sửa đơn hoặc tạm chặn một số nghiệp vụ ở hệ thống cũ.
2. Cách xử lý **đơn đã gửi nhưng chưa nhận xác nhận**, chuyến giao đang trên đường, hóa đơn chờ phát hành, sao kê chờ nhận.
3. Mốc trích xuất và kiểm đếm đơn/dòng, tồn, chứng từ giao, AR và khoản thu; người ký xác nhận nguồn.
4. Quy tắc chuyển đổi từng trạng thái sang ERP mới; cách xác định chủ xử lý các ngoại lệ.
5. Chạy tải, đối soát và ký nhận dữ liệu; kiểm tra quyền, API, hàng đợi và giao dịch mẫu trước khi mở.
6. Tiêu chí **go/no-go**, điểm quyết định rollback, và cách bảo đảm không ghi cùng một giao dịch ở hai hệ thống khi quay lui.
7. Kênh hỗ trợ, phân công trực, báo cáo O2C trong hypercare và lịch đối soát hằng ngày ban đầu.

Nếu hệ thống cũ và mới chạy song song, phải xác định **hệ thống ghi sổ gốc cho từng loại giao dịch trong từng thời điểm** và cách đồng bộ. Không chỉ viết “chạy song song 2 tuần” mà thiếu cơ chế quyết định ở đâu là bản ghi có hiệu lực.

## 13. KPI và dấu hiệu O2C đang vận hành sai

KPI nên giúp người quản lý tìm nguyên nhân tại **điểm nối quy trình**, không chỉ báo cáo doanh số.

| KPI | Công thức/định nghĩa tham khảo | Cần lưu ý khi đo |
|---|---|---|
| **Thời gian xử lý đơn** | Từ thời điểm tiếp nhận hợp lệ đến lúc xác nhận hoặc giải phóng thực hiện | Tách đơn chờ tín dụng, chờ dữ liệu và đơn lỗi hệ thống. |
| **OTIF (On-Time In-Full)** | Tỷ lệ đơn/dòng giao đúng ngày cam kết và đủ lượng theo phạm vi đo | Định nghĩa “đúng hạn”, đối tượng đo và cách tính giao nhiều chuyến. |
| **Tỷ lệ giao sai lệch** | Số giao thiếu/sai/lỗi so với số giao trong phạm vi | Phân loại nguyên nhân kho, vận chuyển, nhập liệu và khách từ chối. |
| **Số ngày từ giao đến lập hóa đơn** | Chênh lệch giữa mốc giao/đủ điều kiện và thời điểm hóa đơn | Không dùng khi mô hình lập hóa đơn trước giao; đo theo chính sách nghiệp vụ. |
| **Tỷ lệ lập hóa đơn chính xác** | Số hóa đơn không cần sửa do lỗi chủ quan / tổng hóa đơn thuộc phạm vi | Loại trừ điều chỉnh thương mại hợp lệ và ghi rõ kỳ đo. |
| **DSO (Days Sales Outstanding)** | Công nợ phải thu bình quân / doanh số bán chịu trong kỳ × số ngày kỳ | Phải thống nhất có/không thuế, phạm vi pháp nhân và phương pháp tính; không thay thế aging. |
| **Nợ quá hạn/tuổi nợ** | Số dư quá hạn phân nhóm theo số ngày quá hạn | Tách nợ đang tranh chấp, tiền đã nhận chưa phân bổ và công nợ khó đòi. |
| **Tỷ lệ tiền chưa phân bổ** | Giá trị tiền nhận nhưng chưa gán được đối tượng/giá trị các khoản thu thuộc phạm vi | Xác định cut-off và loại trừ khoản ứng trước hợp lệ nếu đo matching hóa đơn. |
| **Số giao chưa lập hóa đơn** | Chứng từ giao đủ điều kiện billing nhưng chưa có hóa đơn hoặc chứng từ phù hợp | Đối chiếu theo lượng và giá trị, ưu tiên phát hiện dồn cuối kỳ. |
| **Sai lệch AR–GL/Bank** | Chênh lệch theo tiền tệ, kỳ, pháp nhân, tài khoản và chứng từ | Có ngưỡng xử lý và owner; giải thích sai lệch thời gian trước khi kết luận lỗi. |

**Ví dụ phân tích nguyên nhân:** doanh thu theo hóa đơn tăng nhưng tiền chưa phân bổ cũng tăng; nguyên nhân có thể là hóa đơn không gửi mã tham chiếu cho khách hoặc sao kê thiếu định danh. Khắc phục không chỉ bằng nhắc thu hồi nợ mà có thể cần thay đổi cấu trúc mã thanh toán và quy tắc matching.

## 14. Bài tập vận dụng: kiểm tra tính toàn vẹn O2C

### Đề bài

Một khách hàng đặt **100 sản phẩm**, giá bán **2 triệu VND/sản phẩm** chưa thuế và giá vốn **1,2 triệu VND/sản phẩm**. Dự án ERP cho phép giao 60 sản phẩm trước, 40 sau. Giả định thuế gián thu **10%** cho bài tập; doanh thu và giá vốn đủ điều kiện ghi nhận theo từng chuyến đã giao. Doanh nghiệp đã lập hóa đơn tương ứng cho cả hai chuyến.

Ngân hàng báo hai khoản thanh toán ban đầu **130 triệu** và **80 triệu VND**; sau đó khách trả lại **2 sản phẩm thuộc chuyến thứ hai**, đủ điều kiện nhập kho theo giá vốn ban đầu và có chứng từ giảm trừ **4,4 triệu VND** bao gồm phần thuế giả định. Ngày cuối, ngân hàng nhận thêm **5,6 triệu VND**.

Hãy giải:

1. Lập quan hệ đơn → hai chuyến giao → hai hóa đơn → khoản thu → credit note; cho biết số tiền từng hóa đơn.
2. Tính doanh thu ròng, thuế giả định ròng, giá vốn ròng và lãi gộp.
3. Tính công nợ còn mở ngay sau hai khoản thanh toán ban đầu, sau credit note và sau khoản thu cuối. Cần thêm bằng chứng nào trước khi đóng AR?
4. Nếu API giao hàng gửi lại cùng một message hai lần, nêu các khóa và kiểm soát cần có để không xuất kho/lập hóa đơn trùng.
5. Trong cutover, hệ thống cũ đã ghi nhận hai hóa đơn và một khoản thu 130 triệu; ERP mới đã nhận 100 đơn vị số lượng đặt. Cần chuyển những gì để **không ghi doanh thu, AR hoặc tiền hai lần**? Trình bày mốc chốt và các chủ sở hữu xác nhận.

### Gợi ý tự đối chiếu

- **Hóa đơn 1:** 60 × 2 triệu = 120 triệu trước thuế, 12 triệu thuế, **132 triệu VND phải thu**. **Hóa đơn 2:** 40 × 2 triệu = 80 triệu trước thuế, 8 triệu thuế, **88 triệu VND phải thu**.
- **Doanh thu ròng:** 200 − 4 = **196 triệu**; **thuế ròng giả định:** 20 − 0,4 = **19,6 triệu**; **giá vốn ròng:** 120 − 2,4 = **117,6 triệu**; **lãi gộp:** 196 − 117,6 = **78,4 triệu VND**.
- **Công nợ:** 220 − (130 + 80) = **10 triệu**; sau credit note 4,4 triệu còn **5,6 triệu**; sau thu cuối **0** nếu các khoản đã được xác thực và phân bổ đúng hai hóa đơn. Cần bằng chứng sao kê, tham chiếu khách/hóa đơn, chứng từ điều chỉnh, quyền phê duyệt và đối chiếu AR–GL.
- **Chống trùng:** lưu ID thông điệp và ID nghiệp vụ nguồn, mã đơn/dòng/chuyến, trạng thái xử lý và khóa duy nhất trong hệ thống đích; retry chỉ cập nhật/hoàn tất giao dịch còn thiếu, không thực thi hàng xuất và hóa đơn lần nữa.
- **Cutover:** phân biệt các đơn còn mở, các lượt giao đã hạch toán, hai hóa đơn còn phải thu theo số dư **sau khoản thu 130 triệu**, và các khoản tiền đã ghi vào ngân hàng/AR ở hệ thống cũ. Chỉ chuyển trạng thái/số dư còn mở theo phương án đối soát được kế toán duyệt; không đồng thời nhập lại hóa đơn như giao dịch mới sinh doanh thu nếu số dư đã có ở GL mở. Mốc chốt, danh mục chứng từ và giao dịch đang bay phải được bán hàng, kho, kế toán, dữ liệu và IT xác nhận.

## 15. Checklist khi nghiệm thu O2C trong dự án ERP

- [ ] Phạm vi O2C và các kênh/hệ thống nguồn–đích đã thống nhất, có sơ đồ as-is/to-be và người sở hữu từng ranh giới.
- [ ] Có quy tắc xác minh khách hàng, giá, thuế, điều khoản thanh toán, tín dụng, hạn mức và các trường hợp phê duyệt ngoại lệ.
- [ ] ERP lưu được ID nguồn, chứng từ và liên kết **dòng đơn – dòng giao – dòng hóa đơn – khoản thu/điều chỉnh**.
- [ ] Luồng giao đủ, giao một phần, thiếu tồn, giao lỗi, trả hàng và thay thế đã có trạng thái, chủ xử lý và chứng từ phù hợp.
- [ ] Thời điểm xuất kho, chuyển giao, lập hóa đơn, ghi doanh thu, thuế, giá vốn và AR được kế toán/pháp lý phù hợp xác nhận.
- [ ] Các kênh API/EDI/WMS/TMS/Ngân hàng có khóa chống trùng, retry an toàn, log, cảnh báo và đối soát.
- [ ] Số liệu khách, hàng, giá, đơn mở, giao chưa lập hóa đơn, hóa đơn/credit note mở, tiền chưa phân bổ và GL đã đối soát khi chuyển đổi.
- [ ] Các ca SIT/UAT xuyên phòng ban, kể cả giao một phần, trả hàng, phân bổ nhiều khoản, lỗi và quyền không hợp lệ đều có bằng chứng.
- [ ] Có đối soát theo số lượng và giá trị ở các điểm nối; sai lệch được phân loại theo nguyên nhân, hạn, người chịu trách nhiệm.
- [ ] Runbook cutover nêu rõ mốc chốt, cách xử lý giao dịch đang bay, cơ chế rollback và việc ngăn ghi cùng giao dịch ở hai ERP.
- [ ] Kế hoạch hypercare theo dõi giao hàng chưa billing, khoản thu chưa phân bổ, nợ quá hạn và lỗi tích hợp; có đội tiếp nhận vận hành.
- [ ] Các chủ quy trình bán, kho, kế toán, dữ liệu, IT và kiểm soát xác nhận đúng phần trách nhiệm; người có quyền mới chốt go/no-go.

## Kết luận

Triển khai **order-to-cash** là thiết kế **một vòng đời giao dịch liên tục**: từ tiếp nhận đơn, duyệt điều kiện bán, giữ và giao hàng, lập chứng từ và ghi nhận phù hợp, đến thu tiền, phân bổ và đối soát, kể cả trả hàng và ngoại lệ. Thành công không chỉ là từng phân hệ ERP chạy đúng riêng lẻ mà là mọi lượng hàng, giá trị, chứng từ, trạng thái và trách nhiệm được nối và kiểm chứng xuyên phòng ban. Khi thiết kế được các điểm bàn giao, mã tham chiếu, quyền quyết định, kiểm soát chống trùng và bộ ca UAT đầu cuối, dự án mới có cơ sở nghiệm thu, cutover và vận hành O2C đáng tin cậy.
