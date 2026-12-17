# Quản lý tồn kho từ nhập, chuyển, kiểm kê đến xuất và điều chỉnh

## 1. Quản lý tồn kho là một quy trình xuyên suốt trong ERP

Một giao dịch nhập kho có thể bắt đầu từ đơn mua hàng, đi qua tiếp nhận, kiểm tra chất lượng, cập nhật tồn kho và công nợ phải trả. Việc chuyển hàng giữa kho liên quan đến người giao, người nhận, vị trí lưu và đôi khi cả vận chuyển. Xuất kho có thể phục vụ bán hàng, sản xuất, bảo trì hoặc nội bộ. Kiểm kê và điều chỉnh nối thực tế tại kho với số liệu của ERP và sổ kế toán. Vì thế, một phân hệ kho hoạt động riêng lẻ chưa đủ: **toàn bộ chuỗi sự kiện phải nhất quán về số lượng, trạng thái, giá trị và người chịu trách nhiệm**.

Trong phạm vi **ERP_IMPLEMENTATION** — triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến tích hợp, phân quyền, di chuyển dữ liệu, kiểm thử liên phòng ban, chuyển đổi hệ thống và hỗ trợ vận hành — chủ đề này là một quy trình đầu-cuối (**end-to-end**) tiêu biểu. Dự án cần thiết kế các điểm giao giữa **mua hàng, kho, bán hàng, sản xuất nếu có, chất lượng, vận chuyển, kế toán và công nghệ thông tin**, rồi kiểm thử các điểm giao đó thay vì chỉ thử từng màn hình.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Mô tả dòng nghiệp vụ và dòng chứng từ của hàng hóa từ **nhập → lưu trữ/chuyển → kiểm kê → xuất → điều chỉnh**.
- Phân biệt tồn vật lý, tồn đã ghi sổ, tồn bị giữ, tồn đã đặt trước và tồn có thể cấp phát; áp dụng đúng cho từng giao dịch.
- Xác định dữ liệu chủ, các tham chiếu liên phòng ban và điều kiện ghi sổ cho từng loại vận động tồn kho.
- Thiết kế kiểm soát phân quyền, duyệt ngoại lệ, truy vết lô/serial và đối soát tồn kho với tài chính.
- Lập kịch bản UAT xuyên suốt cho tình huống bình thường và tình huống sai lệch, giao dịch dở dang, chuyển kho đang đi đường.
- Giải một ví dụ số liệu minh họa với số lượng, giá trị và bút toán điều chỉnh có thể đối chiếu.

## 2. Các khái niệm cần thống nhất trước khi cấu hình

Tên trường và trạng thái có thể khác nhau tùy ERP, nhưng quy tắc nghiệp vụ cần nhất quán.

| Khái niệm | Ý nghĩa thực hành | Điểm dễ nhầm |
|---|---|---|
| **SKU/mã vật tư** | Định danh loại hàng hoặc vật tư cần quản lý | Một SKU có thể có nhiều lô, vị trí và đơn vị tính. |
| **Kho (warehouse)** | Đơn vị quản lý tồn kho ở cấp cơ sở hoặc điểm phân phối | Kho khác với vị trí kệ/ô chứa (*bin/location*). |
| **Tồn thực tế (physical on-hand)** | Hàng hiện diện vật lý theo thời điểm kiểm tra | Chưa chắc đã được ghi nhận đúng vào ERP. |
| **Tồn ghi sổ (book/on-hand in ERP)** | Số lượng hệ thống đã ghi nhận theo giao dịch được hạch toán/cập nhật | Có thể lệch thực tế do chứng từ chưa xử lý. |
| **Tồn khả dụng (available)** | Phần có thể cấp phát theo chính sách giữ hàng, đặt trước và chất lượng | Không mặc nhiên bằng tổng tồn ghi sổ. |
| **Đặt trước (reservation/allocation)** | Số lượng dành cho đơn hoặc nhu cầu cụ thể | Thông thường chưa làm giảm tồn vật lý. |
| **Hàng giữ/khóa (quality hold/blocked)** | Hàng chưa được phép cấp phát hoặc bán | Có thể vẫn được tính trong tồn sở hữu nhưng không khả dụng. |
| **Hàng đang chuyển (in transit)** | Hàng đã rời điểm gửi nhưng chưa được nhận tại điểm đến trong quy trình hai bước | Không tự động là hàng thiếu hoặc hàng đã bán. |
| **Lô/serial** | Mã theo dõi nhóm sản xuất hoặc từng đơn vị | Có thể cần kiểm soát hạn dùng, thu hồi, bảo hành. |
| **Inventory valuation** | Giá trị tồn kho theo phương pháp được doanh nghiệp phê duyệt | Không suy ra giá trị từ số lượng × giá bán. |

Ví dụ, kho A có 100 chiếc trong ERP, trong đó 15 chiếc bị giữ để kiểm tra và 25 chiếc đã đặt trước cho đơn bán. Nếu không có ràng buộc khác, tồn khả dụng để cấp thêm là **60 chiếc**, tính bằng `100 − 15 − 25`. Công thức thực tế có thể còn tính tồn an toàn, quy tắc cấp phát theo lô và nguồn hàng tương lai; phải **định nghĩa nhất quán**, không dùng tổng tồn vật lý làm tồn sẵn sàng bán.

### Dữ liệu chủ tối thiểu

- **Mã vật tư/SKU:** loại hàng, nhóm hàng, đơn vị tính cơ sở, đơn vị mua/bán và quy tắc chuyển đổi; trạng thái hoạt động.
- **Cấu trúc kho:** pháp nhân, chi nhánh, kho, khu vực, bin; chính sách chuyển kho, kiểm kê và quyền truy cập.
- **Định danh theo dõi:** lô, serial, hạn dùng, ngày sản xuất, trạng thái chất lượng khi có yêu cầu.
- **Chính sách tồn:** tồn an toàn, phương pháp chọn hàng (FIFO/FEFO tùy nghiệp vụ), cho phép hay cấm âm kho, quy tắc reservation.
- **Chính sách kế toán:** phương pháp xác định giá vốn, tài khoản hàng tồn, chênh lệch kiểm kê, giá vốn, hàng đang chuyển, phân bổ theo pháp nhân/kho.
- **Quan hệ tích hợp:** mã vật tư giữa ERP–WMS–POS–MES–thương mại điện tử và khóa định danh giao dịch để chống ghi trùng.

Nếu dữ liệu chủ sai, mọi bước sau có thể sai theo. Ví dụ quy đổi “1 thùng = 12 cái” bị nhập thành “1 thùng = 10 cái” sẽ gây lệch kiểm kê và giá trị, dù màn hình nhập và xuất đều báo thành công.

## 3. Bản đồ quy trình đầu-cuối và các điểm kiểm soát

```mermaid
flowchart TD
    A[Đơn mua/đơn điều chuyển/lệnh hoàn trả] --> B[Tiếp nhận và kiểm tra hàng]
    B --> C{Hàng đạt điều kiện?}
    C -->|Không| D[Giữ hàng, xử lý ngoại lệ/trả lại]
    C -->|Có| E[Ghi nhận nhập kho và giá trị]
    E --> F[Lưu vị trí và quản lý khả dụng]
    F --> G{Nhu cầu phát sinh}
    G -->|Chuyển kho| H[Xuất chuyển: hàng đang đi đường]
    H --> I[Kho đích nhận và đối soát]
    I --> F
    G -->|Kiểm kê| J[Đếm thực tế và so với tồn sổ]
    J --> K{Có chênh lệch?}
    K -->|Có| L[Điều tra, phê duyệt điều chỉnh]
    L --> F
    K -->|Không| F
    G -->|Đơn xuất| M[Giữ hàng, chọn hàng, kiểm tra và xuất]
    M --> N[Ghi nhận xuất/giá vốn theo cấu hình]
    D --> O[Xử lý trả hàng hoặc nhận lại sau khi đạt]
    O --> F
```

Mọi nhánh phải có **trạng thái chứng từ, người chịu trách nhiệm, dấu thời gian và định danh tham chiếu**. Điều quan trọng là xác định **thời điểm vận động thực tế** và **thời điểm hệ thống chính thức ghi nhận**: nếu nhân viên chuyển hàng đi lúc 10:00 nhưng chứng từ chỉ được xác nhận lúc 14:00, các báo cáo giữa hai thời điểm có thể cho kết quả khác nhau. Cần thiết kế quy tắc cắt kỳ và cảnh báo chứng từ tồn đọng.

### Các điểm kiểm soát xuyên suốt

| Điểm | Câu hỏi kiểm soát | Bằng chứng |
|---|---|---|
| Trước nhập | Có đơn mua, lệnh chuyển hoặc lý do hợp lệ không? | PO/ASN/transfer order/return authorization |
| Sau nhận | Số thực nhận, lô/serial, trạng thái chất lượng đã được xác nhận chưa? | Goods receipt, phiếu cân/đếm, biên bản QC |
| Khi chuyển | Hàng đang ở kho gửi, đang đi đường hay đã nhận tại kho đích? | Phiếu xuất chuyển, vận đơn, phiếu nhận |
| Khi kiểm kê | Có khóa/cô lập giao dịch và thời điểm chụp tồn sổ rõ không? | Count sheet, snapshot, lịch sử đếm |
| Khi xuất | Đơn được phép cấp, tồn khả dụng đủ, đúng lô/serial không? | Phiếu xuất, picking list, giao hàng |
| Khi điều chỉnh | Nguyên nhân, mức chênh, thẩm quyền duyệt và bút toán có rõ không? | Adjustment request, approval, audit log |
| Cuối ngày/kỳ | Tồn phụ kho, sổ tổng hợp và giao diện có đối chiếu được không? | Báo cáo đối soát số lượng và giá trị |

## 4. Nhập kho: từ nguồn hàng đến tồn được phép sử dụng

Nguồn nhập phổ biến gồm mua từ nhà cung cấp, nhận điều chuyển, thành phẩm từ sản xuất, hàng khách trả lại hoặc nhập sau sửa chữa. Các nguồn này **khác điều kiện ghi nhận**: nhập mua gắn đơn mua và hóa đơn; hàng trả lại gắn chứng từ bán gốc; thành phẩm liên kết lệnh sản xuất; chuyển kho nội bộ không phải một giao dịch mua mới.

### 4.1. Trình tự nhập mua có kiểm soát

1. **Mua hàng** tạo và duyệt đơn mua (PO), xác nhận nhà cung cấp, mặt hàng, đơn vị tính, số lượng, kho nhận, giá và chính sách cho phép nhận dư/thiếu.
2. **Kho** tiếp nhận hàng thực tế, kiểm tra chứng từ giao, đếm số lượng, ghi nhận lô/serial/hạn dùng và tình trạng bao bì; nếu có hệ thống WMS, đồng bộ dữ liệu nhận hàng về ERP.
3. **Chất lượng** kiểm tra theo quy tắc, phân loại đạt, cần kiểm, bị giữ hoặc trả nhà cung cấp. Hàng ở trạng thái chờ kiểm có thể hiện diện vật lý nhưng không được xuất bán.
4. **ERP** tạo và xác nhận phiếu nhận hàng (*goods receipt*) theo khối lượng đã được chấp nhận, cập nhật tồn và bút toán tương ứng theo cấu hình kế toán; phần PO chưa nhận vẫn còn mở hoặc đóng theo quy định.
5. **Kho** đưa hàng vào vị trí lưu (*putaway*), xác nhận vị trí/lô, theo dõi sai lệch giữa hàng ở khu tiếp nhận và khu chính.
6. **Kế toán mua hàng** đối chiếu PO–phiếu nhận–hóa đơn theo quy tắc doanh nghiệp (thường gọi *three-way matching*) để xử lý chênh lệch số lượng, giá và thời điểm.

**Ví dụ:** PO đặt 100 chiếc, nhà cung cấp giao 95 chiếc đạt kiểm tra và 5 chiếc hỏng. Không được ghi nhận “nhập kho khả dụng 100” chỉ vì PO đặt 100. Có thể ghi nhận 95 đạt và 5 chờ xử lý hoặc từ chối theo thiết kế; trạng thái PO còn thiếu và công nợ liên quan phải phù hợp với kết quả thực nhận. Sự kiện giữ hàng, trả lại hay chấp nhận ngoại lệ cần có chứng từ tương ứng.

### 4.2. Những quyết định cần chốt trong fit-gap

| Tình huống | Quyết định cấu hình/kiểm soát |
|---|---|
| Nhận nhiều đợt cho một PO | Có cho phép nhận từng phần, đóng PO khi nào, cách theo dõi phần còn lại? |
| Nhận vượt PO | Cấm, cho dung sai có ngưỡng hay yêu cầu duyệt? |
| Hàng sai lô/serial, hết hạn | Chặn hay đưa vào khu giữ, ai quyết định trả lại? |
| Chuyển đổi đơn vị tính mua → tồn | Quy tắc quy đổi, làm tròn, người duyệt và cách đo chênh? |
| Hóa đơn trước/sau nhận hàng | Dùng tài khoản/tạm ghi nhận nào và thời điểm đối chiếu? |
| ERP và WMS đều ghi nhận nhập | Hệ thống nào là nguồn sự kiện có thẩm quyền, làm sao chống ghi trùng? |

Trong một số ERP, **ghi nhận goods receipt** và **hoàn thành putaway tới bin** là hai bước khác nhau. Không tự xem kho đã sẵn sàng xuất ngay sau goods receipt nếu hàng còn chờ kiểm hoặc chưa được xác nhận vào vị trí.

## 5. Chuyển kho: chuyển vị trí, chuyển kho và chuyển pháp nhân

Cùng từ “chuyển hàng” nhưng tác động tới tồn và kế toán khác nhau:

| Loại di chuyển | Bản chất | Ảnh hưởng tồn và giá trị |
|---|---|---|
| Chuyển bin trong một kho | Thay vị trí chứa | Không đổi tổng số lượng kho; giá trị thường không đổi. |
| Chuyển kho nội bộ cùng pháp nhân | Chuyển nơi giữ hàng | Tổng tồn sở hữu toàn pháp nhân thường không đổi; thay phân bố theo kho và có thể qua tồn đang chuyển. |
| Chuyển giữa pháp nhân | Có thể là giao dịch mua/bán nội bộ hoặc chuyển quyền sở hữu | Có thể phát sinh chứng từ mua/bán nội bộ, thuế, công nợ và định giá riêng theo quy định. |
| Chuyển trạng thái chất lượng | Từ khả dụng sang bị giữ hoặc ngược lại | Thay lượng khả dụng; không mặc nhiên thay tổng lượng sở hữu. |

### Một bước và hai bước

**Chuyển một bước:** cùng một sự kiện xác nhận đồng thời giảm kho nguồn và tăng kho đích. Thích hợp khi vận chuyển tức thời hoặc được kiểm soát trong cùng địa điểm.

**Chuyển hai bước:** kho nguồn xác nhận xuất chuyển; hàng mang trạng thái **đang đi đường**; kho đích kiểm nhận rồi xác nhận nhập. Phù hợp cho vận chuyển liên địa điểm và cần đối soát mất mát/thiếu hàng trên đường.

Ví dụ chuyển 30 chiếc từ kho A sang B:

| Thời điểm | A | Đang chuyển | B | Tổng số thuộc phạm vi |
|---|---:|---:|---:|---:|
| Trước khi xuất chuyển | 100 | 0 | 20 | 120 |
| A đã giao, B chưa nhận | 70 | 30 | 20 | 120 |
| B nhận đủ | 70 | 0 | 50 | 120 |

Ba dòng trên chỉ nói về **số lượng trong cùng phạm vi sở hữu**; không bao gồm giao dịch bán, mất hàng hay điều chỉnh. Nếu chỉ nhìn số kho A và B khi đang đi đường sẽ thấy 90 thay vì 120, dễ kết luận sai là thiếu 30. Báo cáo phải công bố riêng số lượng in transit và các chứng từ quá hạn.

### Ngoại lệ khi chuyển hai bước

- **B nhận thiếu:** nguồn xuất 30 nhưng đích nhận 28. Giữ 2 ở trạng thái chênh/đang điều tra theo cấu hình; không tự xóa 2 chỉ để cân số.
- **B nhận dư:** kiểm tra mã hàng, đơn vị tính, lô và việc quét trùng; tạo quy trình xử lý ngoại lệ thay vì tăng tự do.
- **Hàng hỏng trong vận chuyển:** xác nhận thời điểm, bên chịu trách nhiệm, biên bản tổn thất và bút toán/chi phí nếu được phê duyệt.
- **Chứng từ treo cuối kỳ:** dùng báo cáo tuổi giao dịch đang chuyển và đối soát giữa kho A, kho B, kế toán.
- **Chuyển liên pháp nhân:** kiểm tra yêu cầu hóa đơn nội bộ, định giá, thuế và điều kiện ghi nhận; không dùng quy tắc chuyển cùng pháp nhân để thay thế.

## 6. Kiểm kê: đo chênh lệch trước khi cho phép điều chỉnh

**Kiểm kê toàn phần** đếm tất cả hàng tại một thời điểm; **kiểm kê chu kỳ (cycle count)** đếm từng nhóm mặt hàng/kho/vị trí theo lịch. Doanh nghiệp có thể ưu tiên hàng giá trị cao, biến động lớn, rủi ro thất thoát hoặc lô gần hạn. Cần xác định người đếm, người giám sát và người phê duyệt chênh lệch; hạn chế để cùng một người quản lý giao dịch và tự xác nhận mất hàng giá trị lớn.

### Quy trình kiểm kê chuẩn

1. **Lập kế hoạch:** xác định kho/bin/SKU/lô, cách chọn mẫu, ngày giờ, người kiểm đếm và ngưỡng đếm lại.
2. **Chốt snapshot:** ghi lại tồn sổ tại thời điểm so sánh. Có thể đóng băng giao dịch trong khu vực đếm hoặc cho giao dịch tiếp diễn nhưng yêu cầu đối chiếu thời điểm và lịch sử phát sinh.
3. **Đếm độc lập:** người đếm ghi số lượng thực tế và thông tin lô/serial, tình trạng hàng. Với kiểm kê mù (*blind count*), không hiển thị tồn sổ cho người đếm ở lượt đầu.
4. **Đối chiếu và đếm lại:** hệ thống tính chênh lệch; giá trị hoặc số lượng vượt ngưỡng cần đếm lại, kiểm tra chứng từ chờ, chuyển kho đang đi đường và lỗi đơn vị tính.
5. **Phân loại nguyên nhân:** ghi nhận nhập/xuất muộn, nhầm bin, trùng mã, thất thoát, hư hỏng, thao tác quét trùng hoặc quy đổi sai.
6. **Phê duyệt điều chỉnh:** người có thẩm quyền quyết định xử lý và mã lý do; ERP tạo chứng từ điều chỉnh có audit trail.
7. **Đối soát sau ghi sổ:** khớp lượng mới tại từng kho/lô/bin và bút toán giá trị; lưu biên bản đếm, ảnh/tem và hồ sơ xử lý.

**Chênh lệch đếm = Số lượng đếm thực tế − Số lượng sổ tại cùng mốc.**

Nếu thực tế 198 nhưng ERP ghi 200, chênh lệch là **−2 chiếc**. Nhưng phải kiểm tra có phiếu xuất 2 chiếc đã phát sinh thực tế trước lúc đếm mà đến sau mới được ghi hệ thống không. Nếu có, ghi nhận đúng giao dịch gốc trước khi xác định cần adjustment; tránh ghi giảm hai lần.

### Kiểm soát khi kiểm kê đồng thời với giao dịch

Ở kho lớn, việc khóa hoàn toàn có thể làm gián đoạn vận hành. Nếu cho phép nhận/xuất trong giờ kiểm kê, cần giữ **mốc thời gian chuẩn và nhật ký giao dịch sau snapshot**, đồng thời quy đổi lượng đếm về cùng một thời điểm với lượng sổ. Ví dụ đếm 100 lúc 10:05, sau đó nhận thêm 10 lúc 10:10; so với tồn hệ thống cuối giờ 110 mà không hiệu chỉnh thời gian sẽ báo sai lệch −10.

## 7. Xuất kho: từ yêu cầu đến xác nhận giảm tồn và hạch toán

Nguồn xuất có thể là đơn bán, lệnh sản xuất, yêu cầu vật tư cho bảo trì, chuyển kho hoặc hàng trả nhà cung cấp. Khi triển khai ERP, cần thống nhất **chứng từ nguồn, quy tắc reservation, xác nhận thực xuất và thời điểm ghi giảm tồn**.

### Xuất phục vụ bán hàng

1. **Bán hàng/OMS** tạo đơn đủ điều kiện, kiểm tra khách hàng, giá, tín dụng và thông tin giao hàng theo chính sách.
2. **ERP/WMS** xác định tồn khả dụng, thực hiện reservation hoặc phân bổ theo kho, lô và thứ tự ưu tiên.
3. **Kho** tạo danh sách lấy hàng (*pick list*), quét đúng SKU/bin/lô/serial, xác nhận lượng đã nhặt.
4. **Đóng gói và kiểm tra:** so đơn, số lượng, tem vận chuyển và điều kiện bảo quản.
5. **Xác nhận xuất (goods issue/shipment):** ghi sự kiện hàng rời kho, cập nhật tồn và bút toán giá vốn hoặc tài khoản phù hợp với loại giao dịch và cấu hình.
6. **Vận chuyển/bán hàng/kế toán:** xác nhận giao hàng, ghi nhận doanh thu và hóa đơn theo chính sách; đối soát chứng từ xuất với hệ thống vận chuyển.

**Điểm tách quan trọng:** đặt trước 20 chiếc thường **không làm giảm tồn vật lý**; xác nhận goods issue 20 chiếc mới làm giảm tồn ghi sổ theo cấu hình. Lúc tạo hóa đơn có thể khác thời điểm goods issue; không đồng nhất tự động doanh thu, công nợ và giá vốn ở mọi ERP.

### Những ngoại lệ khi xuất

| Ngoại lệ | Cách kiểm soát |
|---|---|
| Tồn khả dụng thiếu so với đơn | Cho xuất một phần, backorder hoặc đổi kho theo chính sách; không tạo âm kho vô hạn. |
| Hàng bị giữ hoặc gần hạn | Chặn xuất hoặc yêu cầu duyệt có kiểm soát; FEFO nếu áp dụng, lưu lô. |
| Nhặt nhầm SKU/serial | Quét xác nhận, cảnh báo và cho đổi lại trước khi ghi goods issue. |
| Giao thiếu/khách từ chối | Phân biệt đã xuất kho, đang vận chuyển, đã giao và hàng trả; tạo chứng từ đảo/trả tương ứng. |
| Hủy sau khi đã ghi xuất | Không xóa lịch sử chứng từ đã ghi sổ; dùng hủy/đảo có tham chiếu theo quy định. |
| Xuất liên pháp nhân | Kiểm tra định giá, chuyển quyền sở hữu, chứng từ tài chính và thuế. |

## 8. Điều chỉnh tồn kho: loại giao dịch được kiểm soát chặt

Điều chỉnh là nghiệp vụ sửa số lượng hoặc giá trị tồn kho có lý do và thẩm quyền. Không nên dùng adjustment để bù cho lỗi chứng từ gốc mà chưa điều tra, vì nó che nguyên nhân thực tế và làm mất khả năng đối soát.

### Các nhóm điều chỉnh thường gặp

- **Chênh kiểm kê:** thiếu/thừa có biên bản đếm và quyết định xử lý.
- **Hư hỏng, hết hạn, mất mát:** yêu cầu đánh giá chất lượng, nguyên nhân, phê duyệt tổn thất.
- **Thay đổi trạng thái chất lượng:** chuyển hàng sang khu giữ hoặc trở lại khả dụng; **không mặc nhiên** làm tăng/giảm tổng số lượng.
- **Sửa sai chứng từ:** ưu tiên đảo/hủy và ghi lại đúng nghiệp vụ gốc nếu ERP cho phép và còn trong kỳ hợp lệ.
- **Điều chỉnh giá trị:** liên quan xác định lại giá, chênh giá mua, dự phòng giảm giá hàng tồn hoặc yêu cầu kế toán; cần kiểm soát riêng với điều chỉnh số lượng.

| Quy tắc kiểm soát | Mục đích |
|---|---|
| Có mã lý do bắt buộc và hồ sơ chứng minh | Giải thích vì sao số thay đổi. |
| Ngưỡng duyệt theo số lượng **và** giá trị | Tránh một điều chỉnh ít chiếc nhưng giá trị lớn lọt kiểm soát. |
| Phân tách người tạo, người đếm, người duyệt | Hạn chế gian lận và sửa số không kiểm chứng. |
| Đảm bảo đúng ngày/giờ nghiệp vụ và kỳ kế toán | Tránh chuyển tổn thất sang sai kỳ. |
| Lưu chứng từ gốc, bút toán và dấu vết thay đổi | Phục vụ kiểm toán, đối soát và phân tích nguyên nhân. |
| Theo dõi tần suất điều chỉnh theo SKU/kho/người dùng | Phát hiện quy trình nhập–xuất có lỗi lặp lại. |

**Ví dụ:** người dùng phát hiện đã ghi xuất nhầm 10 chiếc trong khi hàng vẫn ở kho. Nếu chứng từ xuất có thể được đảo đúng kỳ và chưa có giao dịch phụ thuộc không thể đảo, nên dùng **reversal** có tham chiếu thay vì tạo một phiếu “nhập điều chỉnh 10” không liên kết. Cách làm đúng tùy quy tắc hệ thống và kế toán của doanh nghiệp nhưng phải giữ nguyên lịch sử và có thể truy vết.

## 9. Tác động kế toán và đối soát giá trị hàng tồn

ERP phải liên kết **sổ kho số lượng** với **sổ phụ tồn kho theo giá trị** và **sổ cái (GL)**. Phương pháp định giá tồn có thể là FIFO, bình quân gia quyền, giá tiêu chuẩn hoặc phương pháp khác được kế toán chấp thuận. Giá trị của cùng một lần xuất có thể khác nhau theo phương pháp; không tự lấy giá PO gần nhất làm giá xuất cho mọi tình huống.

### Minh họa nguyên tắc ghi nhận, không phải định khoản áp dụng bắt buộc

| Giao dịch | Ảnh hưởng kho | Tác động kế toán thường gặp, phụ thuộc cấu hình |
|---|---|---|
| Nhập mua đạt điều kiện | Tăng số lượng tồn | Tăng hàng tồn; đối ứng hàng đã nhận chưa có hóa đơn (GR/IR) hoặc tài khoản phù hợp. |
| Chuyển cùng pháp nhân | Giảm kho A, tăng kho B/in transit | Tổng giá trị sở hữu không tăng; có thể chuyển giữa tài khoản/kho nếu cấu hình phân biệt. |
| Xuất bán và ghi nhận giá vốn | Giảm tồn | Giảm hàng tồn, tăng giá vốn khi điều kiện kế toán tương ứng được đáp ứng. |
| Xuất cho sản xuất | Giảm nguyên vật liệu | Tăng giá trị sản xuất dở dang/chi phí theo thiết kế. |
| Thiếu kiểm kê được duyệt | Giảm số lượng và giá trị | Giảm hàng tồn, ghi nhận khoản chênh/tổn thất hoặc tài khoản chờ xử lý theo quy định. |
| Thừa kiểm kê được duyệt | Tăng số lượng và giá trị | Tăng hàng tồn và tài khoản đối ứng theo chính sách có phê duyệt. |
| Giữ hàng chờ kiểm | Giảm lượng khả dụng | Không nhất thiết phát sinh bút toán giá trị nếu chỉ đổi trạng thái. |

**Đối soát hai chiều:** từ chứng từ nhập–xuất–điều chỉnh tổng hợp thành số lượng/giá trị kho; từ số dư tài khoản GL truy ngược về các chứng từ gây biến động. Kiểm tra chứng từ treo, giao dịch ghi vào sai kỳ, chênh tỷ giá, giá tạm và biến động sau khóa sổ.

Công thức cầu nối cơ bản cho **một phạm vi tồn kho và một kỳ kế toán xác định**:

```text
Tồn cuối kỳ (số lượng) = Tồn đầu kỳ
                       + Nhập ngoài phạm vi
                       - Xuất ra ngoài phạm vi
                       +/- Điều chỉnh số lượng

Tồn cuối kỳ (giá trị)  = Giá trị đầu kỳ
                       + Giá trị nhập và các khoản vốn hóa được duyệt
                       - Giá trị xuất
                       +/- Điều chỉnh, đánh giá lại theo chính sách
```

**Không cộng chuyển nội bộ hai lần** khi báo cáo toàn pháp nhân: lượng rời kho A và vào kho B phải triệt tiêu trong tổng sở hữu, còn hàng đang chuyển vẫn được phản ánh theo chính sách. Nếu phạm vi chỉ là **kho A**, chuyển sang B lại chính là một dòng xuất khỏi phạm vi đó.

## 10. Ví dụ định lượng xuyên suốt: nhập → chuyển → kiểm kê → xuất

Tình huống **giả định để học**, toàn bộ hàng thuộc **một pháp nhân**, một SKU X, đơn vị tính là chiếc. Cả hai kho dùng FIFO để tính giá trị xuất; không có thuế, phí vận chuyển, hàng bị giữ hoặc giao dịch nào khác. Giả định các giao dịch diễn ra và được ghi nhận **theo đúng thứ tự bên dưới**, việc chuyển hai bước đã hoàn tất trước kiểm kê. Tiền tệ là **nghìn đồng**.

### 10.1. Dữ liệu ban đầu

- Kho A có **100 chiếc SKU X × 50 nghìn/chiếc = 5.000 nghìn đồng**.
- Kho B chưa có SKU X.
- Nhập mua thêm **40 chiếc × 52 nghìn/chiếc = 2.080 nghìn đồng** tại A.
- Chuyển **30 chiếc từ A sang B**, xác nhận B nhận đủ.
- Kiểm kê sau chuyển: ERP dự kiến A còn 110, thực tế đếm **108**. Xác minh thiếu **2 chiếc** và được phê duyệt điều chỉnh.
- Sau điều chỉnh, A xuất **60 chiếc** phục vụ đơn bán; giả định định giá FIFO và phát sinh giá vốn khi goods issue.

### 10.2. Sổ vận động và giá trị

| Sự kiện | Kho A (chiếc) | Kho B (chiếc) | Tổng (chiếc) | Tổng giá trị tồn (nghìn đồng) |
|---|---:|---:|---:|---:|
| Đầu kỳ | 100 | 0 | 100 | 5.000 |
| Nhập mua 40 chiếc giá 52 | 140 | 0 | 140 | 7.080 |
| Chuyển nội bộ 30 A → B, đã nhận đủ | 110 | 30 | 140 | 7.080 |
| Kiểm kê thiếu 2 tại A, đã duyệt giảm | 108 | 30 | 138 | 6.980 |
| A xuất bán 60 chiếc | 48 | 30 | 78 | 3.980 |

Diễn giải FIFO cụ thể:

1. Sau nhập, A có hai lớp giá: **100 chiếc × 50** và **40 chiếc × 52**.
2. Chuyển 30 từ lớp 50 sang B: A còn **70 × 50 + 40 × 52 = 5.580**; B có **30 × 50 = 1.500**. Tổng không đổi: **7.080**.
3. Điều chỉnh thiếu 2 tại A theo FIFO và giả định được định giá **2 × 50 = 100**: A còn **68 × 50 + 40 × 52 = 5.480**. Đây là ví dụ xác định giá cho adjustment; trên ERP thật, quy tắc định giá chênh lệch phải theo cấu hình/phê duyệt kế toán.
4. Xuất 60 từ lớp 50: giá vốn **60 × 50 = 3.000**. A còn **8 × 50 + 40 × 52 = 2.480**; B còn **30 × 50 = 1.500**.

Hai phép đối soát độc lập:

```text
Số lượng cuối = 100 + 40 - 2 - 60 = 78 chiếc

Giá trị cuối = 5.000 + 2.080 - 100 - 3.000
             = 3.980 nghìn đồng

Phân theo kho = A 2.480 + B 1.500
              = 3.980 nghìn đồng
```

Giả sử thực hiện ghi sổ theo chính sách nói trên, bút toán về nguyên tắc:

| Giao dịch | Nợ | Có | Giá trị (nghìn đồng) |
|---|---|---|---:|
| Nhập mua hàng | Hàng tồn kho | Hàng nhận chưa hóa đơn/đối ứng phù hợp | 2.080 |
| Chuyển A → B | Tồn kho B hoặc hàng đang chuyển (tùy bước) | Tồn kho A | 1.500 |
| Thiếu kiểm kê đã duyệt | Chi phí tổn thất/chênh lệch hoặc chờ xử lý | Hàng tồn kho A | 100 |
| Xuất bán ghi giá vốn | Giá vốn hàng bán | Hàng tồn kho A | 3.000 |

**Điểm kiểm soát:** Bút toán chuyển nội bộ trên có thể chỉ là chuyển kho ở sổ phụ và **không tạo bút toán GL mới** nếu toàn bộ kho dùng chung tài khoản. Không tính 1.500 của chuyển kho thành chi phí mua mới hay giảm giá trị sở hữu. Thời điểm đối ứng mua hàng, ghi giá vốn và định khoản tổn thất phải đối chiếu chính sách kế toán hiện hành.

### 10.3. Nếu xảy ra sự cố trong chính ví dụ này

- **B chỉ nhận 28/30:** ghi nhận 2 đang đi đường hoặc sai lệch cần điều tra, tùy quy trình chuyển; không thể chỉ xóa khỏi A và bỏ quên hàng chưa nhận.
- **Kiểm kê 108 nhưng có 2 chiếc đã xuất mà chưa post:** trước khi duyệt thiếu kiểm kê, cần xử lý chứng từ xuất có thời điểm tương ứng để không ghi giảm lần hai.
- **Đơn xuất yêu cầu 65 nhưng A khả dụng 60:** áp dụng quy tắc giao một phần/backorder hoặc xin chuyển bổ sung; không cố ghi xuất vượt tồn đã kiểm soát.
- **Một chứng từ xuất bị hệ thống tích hợp gửi lại:** kiểm tra idempotency và tham chiếu chứng từ để không ghi giảm tồn hai lần.

## 11. Phân quyền, dữ liệu và tích hợp cần thiết khi triển khai

### 11.1. Ma trận vai trò tối thiểu

| Vai trò | Quyền thường có | Điều kiện kiểm soát |
|---|---|---|
| Nhân viên nhận kho | Tạo/ghi số lượng thực nhận, ghi lô/serial | Không tự duyệt vượt dung sai hoặc điều chỉnh mất mát lớn. |
| Nhân viên chuyển/xuất | Tạo phiếu chuyển, lấy hàng, xác nhận giao | Chỉ thao tác kho/bin được phân công; chống ghi hai lần. |
| Nhân viên kiểm kê | Nhập kết quả đếm | Không được tự phê duyệt chênh lệch vượt ngưỡng. |
| Trưởng kho | Kiểm tra ngoại lệ, duyệt theo ngưỡng được giao | Có log và quyền giám sát độc lập. |
| Kiểm soát chất lượng | Chuyển trạng thái đạt/giữ/trả theo quy định | Không tự sửa số lượng khi không có chứng từ. |
| Chủ dữ liệu/master data | Duyệt SKU, đơn vị tính, lô, kho | Mọi thay đổi có ảnh hưởng tồn lịch sử cần quy trình chuyển đổi. |
| Kế toán kho/tài chính | Kiểm tra định giá, điều chỉnh giá trị, đối chiếu GL | Tách kiểm soát bút toán và thao tác kho vật lý. |
| Quản trị hệ thống/tích hợp | Quản lý mapping, quyền kỹ thuật, log và retry | Không dùng tài khoản admin để tự phát sinh giao dịch nghiệp vụ không được duyệt. |

Áp dụng **phân tách nhiệm vụ (SoD)** cho trường hợp người tạo yêu cầu điều chỉnh, người đếm, người duyệt và người ghi sổ. Có thể một hệ thống tự post sau khi được duyệt; điều cần đảm bảo là **nguồn quyết định và kiểm soát độc lập**, chứ không nhất thiết mọi nút đều do người khác nhau bấm.

### 11.2. Ranh giới ERP – WMS – vận chuyển – kế toán

Ở doanh nghiệp dùng WMS, cần xác định hệ thống nào là **nguồn có thẩm quyền** của từng sự kiện:

| Sự kiện/dữ liệu | Nơi phát sinh thường gặp | Điều kiện đồng bộ về ERP |
|---|---|---|
| PO được duyệt | ERP/mua hàng | WMS nhận thông tin chờ tiếp nhận, tránh tạo PO trùng. |
| Số thực nhận, bin, lô | WMS hoặc ERP tại kho | Chỉ post một lần, có mã nguồn giao dịch, báo lỗi/đối soát. |
| Lệnh chuyển | ERP hoặc WMS tùy kiến trúc | Có mã lệnh duy nhất, trạng thái đi đường và nhận hàng. |
| Kết quả kiểm kê | Thiết bị đếm/WMS | Ghi số đếm, snapshot và lý do; duyệt trước khi post adjustment. |
| Xác nhận xuất thực tế | WMS hoặc ERP | Truyền số lượng, lô, thời điểm xuất, không gửi trùng gây giảm kho hai lần. |
| Ghi giá trị và GL | ERP tài chính theo thiết kế | Số lượng và giá trị đối chiếu, các giao dịch thất bại có queue và owner. |

Một lần đồng bộ thành công về mặt HTTP chưa chắc đã là giao dịch ERP đã được ghi hợp lệ. Cần xác nhận **mã chứng từ, trạng thái post và số lượng/giá trị thực tế**, hỗ trợ retry an toàn, lưu dấu vết và cơ chế đối soát giữa nguồn–đích theo giờ/ngày.

## 12. Bộ kịch bản UAT xuyên suốt trước go-live

Kiểm thử theo hành trình từ phát sinh chứng từ đến đối soát và hạch toán, đồng thời thử cả quyền được phép và quyền bị cấm. Đây là ví dụ bộ tối thiểu; dự án phải bổ sung tình huống pháp nhân, kho, lô, yêu cầu pháp lý và tích hợp đặc thù.

| ID | Kịch bản | Kết quả mong đợi và bằng chứng |
|---|---|---|
| INV-01 | Nhập đủ từ PO, đơn vị tính trùng | ERP ghi đúng số thực nhận, giảm phần PO còn mở, tồn và đối ứng kế toán đúng; có link chứng từ. |
| INV-02 | Nhập một phần, nhận dư/thiếu | Dư bị chặn hoặc duyệt theo dung sai; phần PO còn mở đúng, không tự đóng sai. |
| INV-03 | Nhập lô sai hạn hoặc hàng chờ QC | Hàng được giữ/không khả dụng; quyền cho phép xuất bị chặn. |
| INV-04 | Chuyển bin trong cùng kho | Tổng lượng và tổng giá trị kho giữ nguyên; vị trí thay đổi đúng. |
| INV-05 | Chuyển hai bước A → B nhận đủ | Tồn A giảm, in transit tăng rồi giảm, B tăng; tổng sở hữu không đổi. |
| INV-06 | Chuyển A → B nhận thiếu | Chênh lệch có trạng thái ngoại lệ/owner, không tự biến mất; đối soát cuối kỳ chỉ ra. |
| INV-07 | Kiểm kê khi có phát sinh sau snapshot | Số đếm được điều chỉnh về cùng mốc; không phát sinh chênh giả. |
| INV-08 | Đếm thiếu, vượt ngưỡng điều chỉnh | Bắt buộc đếm lại và phê duyệt; người không có quyền không thể tự post. |
| INV-09 | Xuất bán đầy đủ sau reservation | Đúng SKU/lô/serial, tồn giảm một lần, giá vốn và chứng từ liên quan khớp. |
| INV-10 | Xuất thiếu hoặc yêu cầu hàng đang hold | Có backorder hoặc chặn theo chính sách; không tự tạo tồn âm. |
| INV-11 | Hủy/đảo một xuất đã post hợp lệ | Có chứng từ reversal tham chiếu, kho/GL khớp lại; không xóa audit trail. |
| INV-12 | WMS gửi cùng một sự kiện nhận/xuất hai lần | Chỉ một giao dịch được post; lần lặp được nhận diện và lưu log. |
| INV-13 | Sai mã/đơn vị tính/lô giữa WMS và ERP | Thông điệp lỗi đi vào hàng chờ, có trace và quy trình sửa/phát lại. |
| INV-14 | Khoá sổ kỳ, chứng từ chờ và đối chiếu GL | Giao dịch muộn được kiểm soát, tồn sổ phụ–GL giải thích được chênh. |
| INV-15 | Người dùng khác kho yêu cầu adjustment | Bị chặn bởi phân quyền, có nhật ký truy cập. |

### Một test case chi tiết

**INV-05 — Chuyển kho hai bước, nhận đủ:**

- **Tiền điều kiện:** SKU X có 100 chiếc khả dụng ở A và 20 ở B; người kho A có quyền xuất chuyển, người B có quyền xác nhận nhận, cả hai cùng thuộc một pháp nhân.
- **Bước 1:** Tạo lệnh chuyển 30 A → B; duyệt theo quy định. Kỳ vọng chưa thay lượng sổ nếu mới tạo yêu cầu.
- **Bước 2:** A xuất chuyển 30. Kỳ vọng A = 70, in transit = 30, B = 20; tổng lượng sở hữu = 120.
- **Bước 3:** B kiểm đếm và xác nhận nhận đủ 30. Kỳ vọng A = 70, in transit = 0, B = 50; tổng = 120.
- **Bước 4:** Đối soát số lượng, chứng từ hai đầu và giá trị theo cùng phương pháp định giá; kiểm tra lịch sử, người xác nhận và thời điểm.
- **Bước 5:** Gửi lại sự kiện “B nhận 30” từ kênh tích hợp để kiểm tra chống ghi lặp. Kỳ vọng B vẫn 50, không phải 80.

Kết quả UAT phải lưu **bước thực hiện, dữ liệu test, expected, actual, ảnh/log chứng từ, người test, defect ID và người ký**. Không nghiệm thu chỉ bằng câu “đã chạy thành công”. Kết quả hàng tồn phải được xác nhận bởi kho/chủ quy trình; kết quả tài khoản và giá trị cần tài chính tham gia.

## 13. Chuẩn bị dữ liệu chuyển đổi, cutover và hypercare

### 13.1. Migration tồn kho

Những dữ liệu cần chốt gồm mã hàng, đơn vị tính, kho/bin, lô/serial/hạn, trạng thái chất lượng, lượng khả dụng/bị giữ/đặt trước, giá trị tồn, chứng từ đang mở, hàng đang đi đường và đơn bán chưa xuất. Phạm vi cụ thể phụ thuộc phương pháp chuyển đổi và yêu cầu truy vết lịch sử đã duyệt.

**Không chỉ chuyển số lượng cuối kỳ.** Nếu bỏ qua hàng đang chuyển và đơn đã cấp phát, ERP có thể cho bán trùng, báo thiếu giả hoặc nhận hàng hai lần ngay sau go-live. Phải quy định hệ thống cũ tiếp tục xử lý tới mốc nào và từ mốc nào ERP mới là nguồn có thẩm quyền.

### 13.2. Đối soát chuyển đổi

| Mức kiểm tra | Điều phải so | Người chấp nhận |
|---|---|---|
| Danh mục | SKU, kho, UOM, lot/serial, trạng thái, số khóa trùng/thiếu | Chủ dữ liệu |
| Số lượng | Tổng theo SKU/kho/lô/bin và hàng đang chuyển, chứng từ mở | Trưởng kho/chủ quy trình |
| Giá trị | Giá trị theo nhóm hàng, tài khoản, kho/pháp nhân, ngoại lệ về giá | Kế toán kho/tài chính |
| Kiểm soát | Quyền tạo/duyệt adjustment, nhật ký giao dịch, kỳ hạch toán | IT/bảo mật và chủ quy trình |
| Tích hợp | Mã giao dịch nguồn–đích, số nhận/ghi, trạng thái lỗi, queue tồn | Chủ tích hợp và các hệ thống liên quan |

### 13.3. Cutover

Một runbook cần có: thời gian đóng băng giao dịch nguồn; xuất snapshot; xác nhận giao dịch đang đi đường; làm sạch ngoại lệ; tải master và tồn đầu; đối soát lượng/giá trị; thử nhập/xuất/chuyển; kích hoạt tích hợp; mở quyền; smoke test; quyết định go/no-go; phương án khôi phục đã đánh giá nếu khả thi. **Không thực hiện thay đổi tồn đầu sau ký đối soát mà thiếu hồ sơ chỉnh sửa và phê duyệt.**

**Tiêu chí quyết định go-live** nên đo được: số dư trọng yếu không còn chênh lệch chưa giải thích; SKU/lô trọng yếu đầy đủ; giao dịch tồn đang chuyển có owner; tích hợp nhập–xuất xử lý lỗi/retry; quyền điều chỉnh và phê duyệt được thử; UAT đầu-cuối đạt và lỗi chặn đã đóng hoặc được xử lý theo thẩm quyền.

### 13.4. Hypercare

Theo dõi hằng ngày phiếu nhập/xuất thất bại, lệnh chuyển treo, điều chỉnh bất thường, tồn âm, lệch sổ kho–GL, lô sai và lỗi đồng bộ. Ticket cần mã giao dịch, SKU/kho, thời điểm, nguyên nhân, mức ảnh hưởng, chủ xử lý và bằng chứng khắc phục. Nếu điều chỉnh thủ công được dùng tạm để duy trì vận hành, phải có phê duyệt, đối soát lại và kế hoạch sửa nguyên nhân gốc.

## 14. Chỉ số theo dõi chất lượng quy trình tồn kho

| KPI | Cách đo tham khảo | Lưu ý |
|---|---|---|
| Độ chính xác kiểm kê | Số dòng SKU–bin/lô kiểm đếm khớp ngưỡng / tổng dòng được đếm × 100% | Cần cùng ngưỡng, cách chọn mẫu và snapshot. |
| Tỷ lệ xuất đúng ngay lần đầu | Số phiếu xuất không phải sửa do lỗi kho / tổng phiếu xuất đủ điều kiện × 100% | Phân loại lỗi nghiệp vụ với sửa hợp lệ. |
| Thời gian nhận đến khả dụng | Thời điểm cho phép cấp phát − thời điểm nhận thực tế | Phân tích riêng thời gian chờ QC. |
| Tỷ lệ chuyển kho đúng hạn | Số lệnh chuyển nhận đủ, đúng hạn / tổng lệnh đến hạn × 100% | Báo thêm lệnh quá hạn và lượng in transit. |
| Tồn âm | Số SKU–kho có lượng âm hoặc số lần phát sinh âm trong kỳ | Phân tích nguyên nhân timing và cấu hình. |
| Tỷ lệ adjustment | Số lần hoặc giá trị điều chỉnh / số giao dịch hoặc giá trị xuất–nhập theo phạm vi | Công bố cả tử, mẫu; khác nhau theo loại hàng. |
| Chênh lệch sổ kho–GL | Giá trị sổ phụ tồn kho − số dư tài khoản GL tại cùng mốc | Tách chênh đã giải thích và chưa giải thích. |
| Lỗi tích hợp tồn kho | Số thông điệp thất bại/chưa xử lý / tổng thông điệp đúng phạm vi × 100% | Theo dõi số lần retry và lỗi ghi trùng. |

Baseline KPI được chốt trước chuyển đổi phải cùng định nghĩa với kỳ sau go-live. Nếu hệ thống cũ tính “tồn kho” bao gồm hàng đang đi đường nhưng báo cáo ERP mới loại hàng đó, cần chuẩn hóa cách đo trước khi so sánh. Tỷ lệ chính xác cao vẫn có thể che thiếu hụt ở mặt hàng giá trị lớn; bổ sung báo cáo chênh lệch **theo giá trị và mức rủi ro**.

## 15. Những lỗi thiết kế hoặc triển khai thường gặp

| Lỗi | Hệ quả | Cách phòng tránh |
|---|---|---|
| Dùng một trạng thái “có hàng” cho mọi loại tồn | Hàng QC hold có thể bị bán | Thiết kế on-hand, blocked, reserved, in transit và available riêng. |
| Mỗi hệ thống tự ghi nhập/xuất cùng một sự kiện | Tăng/giảm tồn hai lần | Chọn nguồn sự kiện, idempotency key, trạng thái post và đối soát. |
| Chuyển kho hai bước nhưng không theo dõi hàng đang chuyển | Thiếu hàng giả, khó quy trách nhiệm thất thoát | Lệnh chuyển, phiếu gửi/nhận, tuổi in transit và người chịu trách nhiệm. |
| So số đếm với số sổ khác thời điểm | Tạo adjustment sai | Chụp snapshot, khóa hoặc điều chỉnh giao dịch trong cửa sổ đếm. |
| Cho nhân viên tự tạo và duyệt adjustment | Rủi ro gian lận, mất dấu vết | SoD, ngưỡng duyệt, mã lý do và log bất biến phù hợp hệ thống. |
| Không thống nhất chuyển đổi đơn vị tính | Lệch lượng và giá trị | Chuẩn hóa UOM, thử quy đổi và kiểm soát làm tròn. |
| Chỉ đối soát số dòng khi migrate | Dữ liệu đủ dòng nhưng sai tiền, SKU, lô | Đối soát chi tiết số lượng và giá trị theo nhiều chiều. |
| Tính hàng chuyển nội bộ là hàng nhập mới | Phóng đại giá trị tồn | Phân biệt phạm vi kho với phạm vi sở hữu pháp nhân. |
| Chạy UAT riêng màn hình mà bỏ qua lỗi xuyên hệ thống | Lỗi xuất hiện ngay sau go-live | Dùng kịch bản PO → GR → kho → xuất/GL và các tình huống ngoại lệ. |

## 16. Bài tập thực hành tổng hợp

Một doanh nghiệp có một SKU Y tại hai kho **A và B cùng pháp nhân**, quản lý theo FIFO, không xét thuế/phí khác. Các giao dịch theo thứ tự và **đều đã được post đúng quy trình**, không có giao dịch nào khác:

- Đầu ngày: A có **80 chiếc × 40 nghìn đồng**, B có **20 chiếc × 40 nghìn đồng**.
- A nhận mua **30 chiếc × 44 nghìn đồng** và được phép xuất toàn bộ.
- A chuyển **25 chiếc sang B**, B xác nhận đủ trước khi phát sinh giao dịch tiếp theo.
- Kiểm kê A sau chuyển thấy thiếu **3 chiếc** so với số sổ, được kiểm tra và duyệt điều chỉnh giảm; giả định điều chỉnh lấy từ lớp FIFO cũ, giá **40 nghìn/chiếc**.
- A xuất bán **50 chiếc**, giá vốn theo FIFO; B không xuất.

**Câu hỏi:**

1. Tính số lượng từng kho và tổng công ty sau khi nhận, sau chuyển, sau điều chỉnh và sau xuất.
2. Tính giá trị giảm tồn của adjustment và giá vốn của lần xuất bán; giải thích vì sao chuyển nội bộ không tạo thêm giá trị hàng tồn toàn pháp nhân.
3. Tính số lượng và giá trị tồn cuối kỳ theo từng kho và tổng.
4. Nếu B chưa xác nhận nhận 25 chiếc mà ERP đã giảm A, báo cáo cần thể hiện số hàng ở đâu?
5. Nếu người lập adjustment đồng thời là người kiểm kê và duyệt điều chỉnh giá trị lớn, kiểm soát nào cần bổ sung?

<details>
<summary>Đáp án tự đối chiếu</summary>

1. Đầu kỳ A 80, B 20, tổng 100. Sau nhập A 110, B 20, tổng 130. Sau chuyển A 85, B 45, tổng 130. Sau thiếu 3: A 82, B 45, tổng 127. Sau xuất 50: A 32, B 45, tổng **77 chiếc**.
2. Sau nhập, A có 80 chiếc lớp 40 và 30 chiếc lớp 44; chuyển 25 từ lớp 40 sang B, còn A 55 lớp 40 và 30 lớp 44. Thiếu 3 theo giả định giá 40: `3 × 40 = 120 nghìn đồng`. Sau thiếu, A còn 52 lớp 40 và 30 lớp 44; xuất 50 lớp 40 nên **giá vốn = 50 × 40 = 2.000 nghìn đồng**. Chuyển cùng pháp nhân chỉ chuyển giá trị giữa kho, không phải mua thêm.
3. A cuối kỳ còn **2 chiếc × 40 + 30 chiếc × 44 = 1.400 nghìn đồng** (32 chiếc). B có đầu kỳ 20 chiếc × 40 và nhận chuyển 25 chiếc × 40, thành **45 chiếc × 40 = 1.800 nghìn đồng**. Tổng cuối **77 chiếc, 3.200 nghìn đồng**. Kiểm tra theo cầu nối: đầu kỳ `100 × 40 = 4.000`; nhập `30 × 44 = 1.320`; điều chỉnh −120; xuất −2.000; cuối `4.000 + 1.320 − 120 − 2.000 = 3.200` (đơn vị nghìn đồng).
4. Trong quy trình chuyển hai bước, 25 chiếc phải nằm ở **hàng đang chuyển (in transit)** cho đến khi B xác nhận; không tự tăng B hoặc coi đó là hàng mất.
5. Áp dụng **người kiểm đếm và người phê duyệt độc lập** với người tạo adjustment; có ngưỡng theo số lượng/giá trị, yêu cầu đếm lại, bằng chứng nguyên nhân và audit log.

</details>

## 17. Danh mục bàn giao tối thiểu cho quy trình tồn kho ERP

Trước khi kết thúc triển khai, nhóm dự án cần bàn giao:

1. **Sơ đồ nghiệp vụ và danh mục chứng từ**: nhập mua/hoàn, chuyển một–hai bước, kiểm kê, xuất bán/sản xuất và điều chỉnh.
2. **Quy tắc tồn và dữ liệu chủ**: SKU, UOM, kho/bin, lô/serial, reservation, blocked, in transit, định giá và ngưỡng cho phép.
3. **Ma trận phân quyền/SoD**: người thực hiện, người duyệt ngoại lệ, người đối soát và người được quyền đảo chứng từ.
4. **Tài liệu tích hợp ERP–WMS–tài chính**: nguồn sự kiện, mapping, khóa chống trùng, retry, xử lý lỗi và chỉ tiêu đối soát.
5. **Bộ UAT có bằng chứng**: luồng chuẩn, giao dịch một phần, lô lỗi, thiếu kiểm kê, hàng chuyển thiếu, hàng giữ, đảo/hủy và kỳ khóa sổ.
6. **Biên bản migration và cutover**: số lượng/giá trị tồn đầu, chứng từ đang mở, hàng đi đường, người ký chấp nhận và nhật ký chênh lệch.
7. **Runbook vận hành và giám sát**: cách xử lý chứng từ treo, điều chỉnh, chênh kho–GL, ticket hypercare, KPI và lịch kiểm kê.

Điều kiện thành công của quy trình tồn kho là **mọi biến động vật lý đều có sự kiện ERP đúng thời điểm, mọi thay đổi số sổ đều có lý do và người được quyền phê duyệt, mọi giá trị kế toán đều truy được về chứng từ nguồn**. Khi các điểm này được thiết kế, kiểm thử và chuyển giao cùng nhau, doanh nghiệp có thể quản lý tồn kho xuyên suốt thay vì xử lý từng sai lệch rời rạc sau go-live.
