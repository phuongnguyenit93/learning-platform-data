# Phân tích exception message, thiếu vật tư và thời điểm cung ứng

> **Chương:** Hoạch định sản xuất  
> **Phạm vi:** SAP_FUNCTIONAL — cấu hình và kiểm chứng quy trình nghiệp vụ SAP trong sản xuất, mua hàng, bán hàng, logistics, tài chính và kiểm soát chi phí; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch.

## 1. Bối cảnh và mục tiêu

Trong hoạch định sản xuất, một lệnh sản xuất có thể đủ công suất máy nhưng vẫn không thực hiện được vì **vật tư đầu vào chưa khả dụng vào đúng ngày cần dùng**. Khi chạy Material Requirements Planning (**MRP**), SAP phân tích tồn kho, nhu cầu, nguồn cung và các tham số kế hoạch để tạo đề xuất bổ sung hoặc phát ra **exception message** (thông điệp ngoại lệ) giúp người lập kế hoạch chú ý đến tình huống cần xử lý.

Thông điệp ngoại lệ là **tín hiệu kiểm tra**, không tự động chứng minh nguyên nhân gốc và cũng không phải bằng chứng hàng đã thiếu trên thực tế. Cùng một dấu hiệu “đề nghị kéo ngày nhận về sớm” có thể bắt nguồn từ nhà cung cấp giao muộn, thời gian xử lý nhập kho, BOM sai định mức, lịch làm việc hoặc nhu cầu bị ghi nhận sai kỳ. Chuyên viên SAP Functional cần lần theo các phần tử MRP, kiểm chứng số lượng và thời điểm, rồi mới đề xuất hành động nghiệp vụ.

Sau bài này, người học có thể:

1. Đọc exception message trong ngữ cảnh đúng **vật tư, plant/MRP area, phiên bản dữ liệu, phần tử chứng từ và thời điểm chạy MRP**.
2. Phân biệt **thiếu vật tư**, **thiếu so với mức tồn an toàn** và **nguồn cung đến không đúng hạn**; tính số thiếu theo trục thời gian.
3. Kiểm tra ngày yêu cầu, ngày nhà cung cấp giao, ngày nhận hàng, thời gian kiểm định/nhập kho và ngày vật tư thực sự sử dụng được.
4. Liên kết kết quả MRP với BOM, đơn mua, yêu cầu mua, lệnh sản xuất, năng lực và lịch công việc để tìm nguyên nhân.
5. Đưa ra phương án xử lý kèm điều kiện, tác động sản xuất–mua hàng–logistics–chi phí và bằng chứng xác nhận sau khi chạy lại kế hoạch.

Trong hệ SAP ECC và SAP S/4HANA, giao diện và khả năng hiển thị có thể khác nhau theo phiên bản, quyền, MRP Live, cấu hình planning area và các ứng dụng Fiori đang được bật. Tài liệu này diễn giải **nghiệp vụ phân tích**, không quy định một mã exception hoặc một thao tác màn hình là đúng cho mọi hệ thống.

## 2. Hiểu các phần tử cần đọc khi xuất hiện exception

MRP so sánh nhu cầu với nguồn cung theo **thời điểm**. Có tổng số lượng đủ ở cuối tháng không có nghĩa là đủ vào ngày lệnh sản xuất cần xuất nguyên vật liệu.

| Khái niệm | Ý nghĩa khi kiểm tra | Điều dễ nhầm |
|---|---|---|
| **Stock/available stock** | Tồn có thể sử dụng sau khi áp dụng phạm vi MRP, loại tồn và quy tắc tính khả dụng. | Cộng cả tồn phong tỏa, kiểm định, hàng lỗi hoặc tồn đã gán cho nhu cầu khác. |
| **Requirement** | Nhu cầu độc lập, nhu cầu phụ thuộc từ BOM, reservation hoặc nhu cầu khác theo thiết lập MRP. | Đếm trùng một nhu cầu ở nhiều biểu diễn hoặc sai ngày cần vật tư. |
| **Receipt** | Nguồn bổ sung: đơn mua, lịch giao, lệnh sản xuất, planned order, purchase requisition, điều chuyển. | Coi đề xuất MRP chưa được phát hành là đơn hàng đã được nhà cung cấp cam kết. |
| **MRP element** | Dòng chứng từ/nhu cầu/nguồn cung trên danh sách stock–requirements. | Nhầm trạng thái kế hoạch của dòng với trạng thái thực thi trên chứng từ gốc. |
| **Available date** | Thời điểm hàng có thể được sử dụng cho nhu cầu sau các bước cần thiết. | Coi ngày giao tại cổng kho là ngày vật tư đã sẵn sàng sản xuất. |
| **Exception message** | Dấu hiệu cần kiểm tra, thường liên quan ngày, số lượng, đề xuất thay đổi hoặc giới hạn hoạch định. | Xem nội dung thông điệp là kết luận cuối cùng mà không đọc phần tử gây ra nó. |

Một phần tử MRP có thể **cố định (firmed)** hoặc chưa cố định. MRP có thể thay đổi đề xuất chưa cố định theo logic được cấu hình, nhưng thường không được tự ý thay thế cam kết từ đơn mua hoặc lệnh đã phát hành. Với mỗi exception, phải biết đó là **planned order**, **purchase requisition**, **purchase order**, **production order**, **stock transfer** hay một loại phần tử khác.

### 2.1. Những nhóm thông điệp thường cần phân tích

| Nhóm tín hiệu | Cách hiểu nghiệp vụ | Kiểm tra đầu tiên |
|---|---|---|
| **Đề nghị nhận sớm hơn (reschedule in/bring forward)** | Nguồn cung đang dự kiến về sau thời điểm nhu cầu cần. | Ngày yêu cầu, ngày hàng khả dụng, cam kết của nhà cung cấp, mức thiếu trước ngày nhận. |
| **Đề nghị nhận muộn hơn (reschedule out/postpone)** | Nguồn cung có thể về quá sớm so với nhu cầu hoặc chính sách hiện tại. | Tồn trung gian, nhu cầu bị dời/hủy, hạn sử dụng, rủi ro lưu kho. |
| **Đề nghị hủy/giảm đề xuất cung** | Lượng cung có thể không còn cần hoặc dư thừa theo kế hoạch mới. | Tính chắc chắn của nhu cầu, trạng thái đơn, chi phí hủy, nguồn cung dùng chung. |
| **Ngày bắt đầu/ngày mở đơn nằm trong quá khứ** | Để đáp ứng ngày yêu cầu, lịch tính toán lùi ra thời điểm không còn khả thi. | Lead time, lịch làm việc, cut-off, ngày chạy MRP và kỳ khóa kế hoạch. |
| **Nguồn cung/nhu cầu nằm trong vùng cố định** | Thuật toán không thể điều chỉnh tùy ý một phần kế hoạch bị khóa. | Planning time fence, firming type, trạng thái chứng từ và quyền thay đổi. |
| **Ngoại lệ về dữ liệu/định lịch** | Kết quả thiếu chính xác hoặc không khả thi do dữ liệu lập kế hoạch hoặc tham số lịch. | BOM, nguồn cung hợp lệ, MRP type, production version, routing, calendar, procurement type. |

**Lưu ý:** tên hiển thị, mã số và tập hợp exception phụ thuộc sản phẩm, phiên bản và cấu hình. “Thiếu vật tư” có thể được nhận ra qua số dư khả dụng âm hoặc một ứng dụng giám sát thiếu hàng **dù không có một exception message mang đúng tên đó**. Không suy luận mã message từ tên nhóm trong bảng.

## 3. Quy trình phân tích một exception từ đầu đến cuối

### Bước 1 — Chốt phạm vi và thời điểm dữ liệu

Ghi lại **material, plant, MRP area, MRP controller, đơn vị tính, ngày/giờ chốt dữ liệu, lần chạy MRP và loại danh sách đang xem**. Nếu vật tư được lập kế hoạch theo MRP area, phải phân tích đúng phạm vi này; tồn ở plant khác hoặc kho khác không mặc nhiên sử dụng được.

Lưu nguyên văn exception message (nếu hệ thống có mã, lưu cả mã), mã chứng từ và dòng lịch giao liên quan. Cần phân biệt thời điểm chạy thuật toán với thời điểm người dùng mở màn hình: một đơn mua có thể đã đổi ngày sau khi chạy MRP, khiến thông điệp cũ không còn phản ánh trạng thái hiện tại.

### Bước 2 — Đọc dòng nhu cầu và nguồn cung theo ngày khả dụng

Xếp các phần tử MRP theo ngày và tính số dư khả dụng dự kiến đơn giản:

\[
PAB_t = PAB_{t-1}+Receipts^{usable}_t-Requirements_t
\]

Trong đó \(PAB_t\) là **projected available balance** sau các phần tử đến hạn ở thời điểm \(t\). Giá trị âm báo nhu cầu chưa được che phủ trong cách tính thuần; **không có nghĩa kho có tồn vật lý âm**. Phải xác định trong hệ thống đang dùng, backlog, các đơn bị mất và mức safety stock đã được đưa vào lượng yêu cầu hoặc số dư như thế nào để tránh trừ hai lần.

Đi qua từng phần tử theo thứ tự thời gian và trả lời:

1. **Ngày nào xuất hiện số dư âm lần đầu?** Ngày này thường quan trọng hơn ngày nhận bổ sung ở kỳ sau.
2. **Dòng yêu cầu nào làm số dư giảm?** Nhu cầu phụ thuộc do BOM, reservation, đơn bán hay dự báo?
3. **Dòng nguồn cung nào được dự tính bù vào?** Đã xác nhận hay chỉ được đề nghị? Có số lượng còn mở và ngày khả dụng hợp lệ không?
4. **Có thiếu hàng thực sự cho ngày sản xuất không?** Kiểm tra thời điểm xuất vật tư tại công đoạn cần dùng; nhu cầu đặt sai ngày có thể tạo tín hiệu giả.
5. **Có vật tư thay thế hoặc chuyển kho được duyệt không?** Phải kiểm tra quy trình thay thế, nguồn tồn, thời gian chuyển và kiểm định, không cộng nguồn khác vào tồn khả dụng một cách tự ý.

### Bước 3 — Đối chiếu dữ liệu chủ và chứng từ gốc

| Nguồn dữ liệu | Trường/chứng từ nên kiểm tra | Dấu hiệu cần điều tra |
|---|---|---|
| Material master/MRP view | MRP type, MRP area, procurement type, lot size, safety stock, planned delivery time, in-house production time, GR processing time, planning time fence | Loại hoạch định sai, thời gian quá ngắn, ràng buộc lô hoặc mức tồn khác thực tế. |
| BOM/production version | Định mức, đơn vị tính, hiệu lực, alternative BOM, scrap, component assignment, production version | Nhu cầu phụ thuộc bị phóng đại, thiếu component hoặc dùng sai BOM. |
| Routing và lịch sản xuất | Ngày bắt đầu, operation, nơi tiêu thụ vật tư, lịch plant/work center, năng lực | Component bị đặt ngày yêu cầu sai, dây chuyền không đủ công suất dù MRP có vật tư. |
| Purchase requisition/PO/scheduling agreement | Lượng mở, ngày xác nhận, supplier, lịch giao, trạng thái release/approval | Đề nghị chưa thành cam kết; ngày giao thực tế trễ so với ngày trong MRP. |
| Production/planned order | Lượng lệnh, trạng thái firm/release, ngày bắt đầu–kết thúc, BOM đã nổ, xác nhận/tiêu thụ | Lệnh đã cố định, nhu cầu không cập nhật khi đổi đơn, sản xuất thiếu nguyên liệu. |
| Inventory và movements | Loại tồn, stock in transit, stock in quality inspection, movement history, reservation | Tồn thực tế không sẵn sàng; chưa ghi nhận nhập/xuất hoặc đã giữ cho công việc khác. |

Một exception có thể cần dữ liệu của **nhiều phân hệ**. Ví dụ, MD04 có thể cho thấy PO 120 kg đến vào ngày 18, nhưng người mua hàng đã nhận xác nhận giao muộn hơn; hoặc kho đã ghi Goods Receipt nhưng hàng vẫn ở trạng thái kiểm định. Khi thấy lệch dữ liệu, cần xác định dòng nào là nguồn sự thật, thời điểm đồng bộ và người chịu trách nhiệm cập nhật.

### Bước 4 — Kiểm chứng ngày cung ứng khả thi

Phân biệt tối thiểu bốn ngày:

```text
Ngày mở/phát hành đơn  →  Ngày nhà cung cấp giao
                                 ↓
                           Ngày kho nhận
                                 ↓
                   Ngày hàng được phép sử dụng
                                 ↓
                       Ngày xuất cho sản xuất
```

Với vật tư mua ngoài, lịch có thể chịu ảnh hưởng của thời gian xử lý mua hàng, planned delivery time, thời gian nhận/kiểm tra chất lượng và ngày nghỉ. Với vật tư tự sản xuất, cần xem lead time sản xuất, công đoạn, nguyên liệu cấp dưới, sản lượng theo lô và khả năng của nguồn lực. Khi các công đoạn có thể song song, không cộng máy móc mọi khoảng thời gian vào một phép tính đơn giản.

**Ngày khả dụng phải không muộn hơn thời điểm nhu cầu cần sử dụng.** Một đơn hàng dự kiến giao cùng ngày bắt đầu sản xuất vẫn có thể trễ nếu vật tư còn phải kiểm định, phân loại hoặc đưa đến dây chuyền.

### Bước 5 — Xác định nguyên nhân và phương án

Đánh giá lần lượt: sai dữ liệu hay sai chứng từ? Nguồn cung thiếu **số lượng**, thiếu **thời gian**, hay cả hai? Ràng buộc nào có thể thay đổi hợp lệ? Những lựa chọn phổ biến gồm:

- Đàm phán kéo sớm ngày giao và xác nhận lại bằng chứng từ/hứa giao phù hợp.
- Điều chuyển hàng sẵn có từ kho/plant khác sau khi đã kiểm tra quyền sử dụng, thời gian vận chuyển và tác động với nhu cầu tại nơi xuất.
- Chọn nhà cung cấp khác, nguồn sản xuất khác hoặc vật tư thay thế **đã được phê duyệt về kỹ thuật và chất lượng**.
- Thay đổi trình tự lệnh, sản xuất lô nhỏ hơn, dời thời điểm tiêu thụ component hoặc dời lệnh thành phẩm sau khi tính lại cam kết với khách hàng.
- Sửa dữ liệu chủ hoặc lỗi tích hợp nếu đã có bằng chứng giá trị hiện tại không đúng; không tự sửa lead time hoặc safety stock để xóa exception khỏi màn hình.
- Chấp nhận ngoại lệ có thời hạn và xin phê duyệt khi không thể xử lý kịp, ghi rõ tác động sản lượng, ngày giao và chi phí.

**Chạy lại MRP và đối chiếu sau thay đổi**: một exception biến mất có thể vì nhu cầu đã bị dời/hủy, không nhất thiết vì kế hoạch đáp ứng được mục tiêu kinh doanh. Phải so sánh số dư, ngày khả dụng, nguồn lực, chứng từ cam kết và KPI sản xuất trước/sau.

## 4. Ví dụ xuyên suốt: vật tư đủ tổng số nhưng đến trễ một ngày

Đây là **dữ liệu giả định cho học tập**, không phải số trích xuất từ SAP thực tế.

### 4.1. Dữ kiện

Ngày kiểm tra là **10/03/2027**. Nhà máy `PL-1000` sản xuất thành phẩm `FG-310`; BOM đang có hiệu lực yêu cầu **2 kg** nguyên liệu `RM-510` cho **1 thành phẩm**. Giả sử không có scrap và không có thay thế vật tư. Nhu cầu xuất vật tư để sản xuất **100 chiếc FG-310 vào ngày 17/03/2027** là:

\[
100\ \text{chiếc FG-310}\times 2\ \text{kg/chiếc}=200\ \text{kg RM-510}.
\]

Thông tin MRP cho `RM-510` ở cùng plant/MRP area:

| Dữ kiện | Giá trị | Ý nghĩa |
|---|---:|---|
| Tồn khả dụng ban đầu ngày 10/03 | 80 kg | Đã loại trừ tồn phong tỏa/kiểm định và lượng không thuộc phạm vi dùng. |
| Reservation cho một lệnh khác ngày 16/03 | 40 kg | Nhu cầu này đã được tính vào dòng yêu cầu và chưa xuất kho. |
| Nhu cầu phụ thuộc của `FG-310` ngày 17/03 | 200 kg | Cần tại công đoạn sản xuất đã giả định. |
| PO đang mở, nhà cung cấp giao ngày 17/03 | 120 kg | Sau nhận và xử lý kho/kiểm định theo giả định, **khả dụng từ 18/03**. |
| Nguồn cung khác đã xác nhận trước ngày 18/03 | 0 kg | Chưa có hàng điều chuyển hoặc đơn khẩn được chấp thuận. |

Giả định các ngày 16–18/03 là ngày làm việc và sự kiện theo đúng thứ tự trong bảng. Để minh họa khả năng tạo **đơn mua mới**, giả sử phát hành từ 10/03 cần **5 ngày làm việc đến nhận + 1 ngày làm việc xử lý nhập kho**, đếm từ ngày làm việc kế tiếp: ngày sớm nhất hàng mới khả dụng là **18/03**. Đây là phép tính tình huống; khi thao tác SAP thật phải tuân theo lịch, cách tính thời gian và cấu hình hiện hành, không áp đặt một quy tắc chung cho mọi trường lead time.

### 4.2. Tính số dư theo dòng thời gian

| Thời điểm/sự kiện | Nhận khả dụng (kg) | Nhu cầu (kg) | Số dư dự kiến sau sự kiện (kg) |
|---|---:|---:|---:|
| 10/03 — tồn mở đầu | — | — | **80** |
| 16/03 — reservation lệnh khác | 0 | 40 | **40** |
| 17/03 — xuất cho `FG-310` | 0 | 200 | **−160** |
| 18/03 — PO 120 kg đã qua xử lý | 120 | 0 | **−40** |

Các phép tính:

```text
Sau reservation 16/03:   80 - 40             =   40 kg
Sau yêu cầu 17/03:       40 - 200            = -160 kg
Sau PO khả dụng 18/03: -160 + 120            =  -40 kg
```

**Kết luận theo đúng thời điểm:** ngày 17/03 thiếu **160 kg** để thực hiện đồng thời hai yêu cầu theo lịch đã nêu. PO 120 kg đến ngày 18/03 **không thể dùng ngược thời gian** để đáp ứng lệnh ngày 17/03. Số dư **−40 kg** sau ngày 18 là chênh lệch thuần tích lũy trong giả định giữ nguyên mọi nhu cầu chưa được đáp ứng; đây không phải số tồn vật lý thực sự. Nếu lệnh phải dừng, nhu cầu bị dời hoặc bị hủy, phải lập lịch lại và tính số dư mới.

Trên hệ thống, tình huống có thể làm xuất hiện đề nghị **kéo sớm PO**, đề nghị **tạo thêm nguồn cung** hoặc cảnh báo về thời gian khả thi, tùy cấu hình và kết quả MRP. Không gán một mã exception cụ thể khi chưa xem thông điệp thật.

### 4.3. Đọc ngoại lệ rồi chọn cách xử lý

| Hướng xử lý | Tính lại theo số liệu | Điều kiện bắt buộc |
|---|---|---|
| **Kéo sớm PO 120 kg để khả dụng ngày 17/03** | Sau reservation còn 40; nhận 120 thành 160; vẫn **thiếu 40 kg** so với yêu cầu 200. | Nhà cung cấp xác nhận giao sớm đủ để nhập/kiểm định xong trước khi xuất; có thêm 40 kg từ nguồn khác. |
| **Chuyển 160 kg từ plant khác, khả dụng ngày 17/03** | 80 − 40 + 160 − 200 = **0 kg** cuối ngày 17; PO 120 vẫn vào ngày 18. | Plant nguồn có hàng có thể xuất, vận chuyển và kho đích nhận kịp; không làm thiếu đơn ở plant nguồn. |
| **Lùi việc xuất cho FG sang 18/03** | Sau reservation còn 40; cộng PO 120 được 160; vẫn **thiếu 40 kg** cho lệnh 200. | Bổ sung thêm 40 kg; tính lại lịch sản xuất, năng lực và ngày giao thành phẩm cho khách. |
| **Giảm/split lượng sản xuất** | Nếu chưa bổ sung gì trước ngày 17, chỉ còn 40 kg ⇒ tối đa **20 chiếc FG-310** tại định mức 2 kg/chiếc, nếu cho phép chạy lô nhỏ. | Lot size, thiết bị, công đoạn, ưu tiên giao hàng và điều kiện sản xuất thực tế cho phép; 80 chiếc còn lại phải được lập kế hoạch lại. |

Trong kịch bản kéo sớm PO, nếu hàng về cổng kho ngày 17 nhưng cần thêm một ngày kiểm định, **ngày khả dụng vẫn là 18/03**. Muốn cấp 120 kg để dùng ngày 17 phải xác nhận được lịch nhận sớm hơn hoặc một quy trình kiểm định rút ngắn **đã được phê duyệt**. Không giải quyết ngoại lệ bằng cách sửa ngày khả dụng trong kế hoạch mà không có thay đổi thực tế.

Ví dụ này cho thấy cần kiểm tra đồng thời **độ trễ 1 ngày** và **thiếu 40 kg ngay cả khi kéo sớm toàn bộ PO**. Cách đọc đơn thuần “PO 120 kg cần reschedule in” có thể bỏ sót phần thiếu lượng còn lại.

## 5. Tìm nguyên nhân gốc thay vì chỉ xử lý thông báo

### 5.1. Ngoại lệ do dữ liệu nhu cầu

- **Sai BOM hoặc đơn vị tính:** thành phẩm dùng 2 kg nhưng BOM ghi 2 đơn vị khác hoặc hệ số quy đổi sai; các nhu cầu phụ thuộc bị đội lên hay giảm sai.
- **BOM/production version hết hiệu lực:** MRP nổ BOM khác với BOM kỹ thuật hoặc phiên bản sản xuất dự định thực hiện.
- **Nhu cầu lặp:** reservation còn mở dù đã xuất vật tư, hoặc lịch sản xuất cũ vẫn tồn tại song song với lịch mới.
- **Ngày tiêu thụ component sai:** nhu cầu được đặt vào ngày khởi động lệnh dù nguyên liệu chỉ cần ở công đoạn sau, hoặc ngược lại.
- **Thay đổi sản lượng chưa đồng bộ:** lệnh thành phẩm đã giảm nhưng yêu cầu vật tư vẫn chưa cập nhật; phải kiểm tra thời điểm tái nổ BOM và chức năng cập nhật lệnh.

### 5.2. Ngoại lệ do dữ liệu cung và thời gian

- **Lead time quá ngắn hoặc quá dài:** planned delivery time, in-house production time, GR processing time hoặc purchasing processing time không phản ánh điều kiện hiện tại.
- **Sai ngày chứng từ:** người mua nhập ngày giao mong muốn thay cho ngày xác nhận thực tế; lịch giao trên PO chưa cập nhật khi supplier đổi cam kết.
- **Sai loại tồn:** hàng quality inspection hoặc blocked stock bị tính là có thể dùng, hoặc hàng đủ chất lượng nhưng chưa được ghi nhận đúng trạng thái.
- **Nguồn cung thiếu hiệu lực:** sourcing list/quota, nguồn mua, special procurement, plant cung ứng hoặc điều kiện chuyển kho không phù hợp thời điểm.
- **Ràng buộc lô và lịch:** MOQ, fixed lot size, lịch nghỉ, giờ cắt giao/nhận làm lượng hoặc ngày đề xuất khác nhu cầu.
- **Kỳ cố định:** planned order bị firm, PO đã phát hành hoặc planning time fence khiến MRP không thể tự thay đổi ngày/lượng theo khuyến nghị.

### 5.3. Khi nào ngoại lệ không phải lỗi dữ liệu?

Nếu mọi dữ liệu đều chính xác nhưng nhà cung cấp không thể giao trước ngày 18/03, thì **thiếu vật tư là rủi ro cung ứng thật**, không phải lỗi cấu hình. Ngược lại, nếu SAP ghi ngày khả dụng 18/03 do GR processing time một ngày nhưng vật tư đã được phê duyệt chuyển ngay vào khu vực cấp phát trong một quy trình riêng, phải kiểm tra quy định thực tế và cấu hình trước khi sửa tham số. Không suy đoán nguồn gốc từ tên exception.

## 6. Phân tích trên hệ thống SAP theo vai trò Functional

Một quy trình thực hành thường gồm:

1. **Xác nhận phần tử đang xem:** trong những hệ thống sử dụng SAP GUI, `MD04` thường dùng để xem danh sách stock/requirements động của material–plant, còn `MD05` là MRP list tại thời điểm lần chạy tạo danh sách (nếu tính năng này được sử dụng). Dữ liệu ở hai nơi có thể khác do biến động sau khi MRP chạy. Những hệ thống S/4HANA có thể dùng ứng dụng Fiori theo dõi khả năng che phủ vật tư và tình trạng thiếu hàng, tùy release và vai trò được cấp.
2. **Mở chi tiết chứng từ nguồn:** kiểm tra PO, lịch giao, xác nhận supplier, planned order/production order, reservation, stock transfer, goods movement và trạng thái release. Ghi mã chứng từ cùng dòng/lịch giao cụ thể.
3. **So sánh MRP trước/sau chạy:** lưu giờ chạy, phạm vi, thông báo ngoại lệ, ngày khả dụng và tồn dự kiến. Xác định thông báo có còn phù hợp với chứng từ cập nhật mới nhất không.
4. **Kiểm tra dữ liệu chủ và BOM:** đối chiếu material master, BOM có hiệu lực, production version, nguồn mua, lot size, lịch, lead time, các giới hạn MRP area và quy tắc firming. Cần biết dữ liệu nào được MRP sử dụng, không chỉ dữ liệu đang hiển thị ở màn hình sửa master.
5. **Mô phỏng phương án:** đánh giá supply có thể kéo sớm, transfer stock, split order, đổi nguồn hay dời lịch. Tính lại lượng thiếu theo từng ngày và xác minh công suất sản xuất, thời gian vận chuyển, nhập kho, kiểm định.
6. **Điều phối người có quyền xử lý:** Purchasing xác nhận cam kết giao; Production Planning quyết định lịch sản xuất; Warehouse/Quality xác nhận ngày sử dụng được; Sales cập nhật giao hàng; Controlling/Finance đánh giá chi phí thay đổi. Chỉ chỉnh sửa chứng từ hoặc master khi có thẩm quyền theo quy trình doanh nghiệp.
7. **Chạy MRP lại và xác minh:** xem số dư không còn âm **vào ngày cần dùng**, không có exception mới nghiêm trọng hơn, các chứng từ dự kiến đã được xử lý theo luồng phê duyệt, và khả năng phục vụ đơn hàng cuối được bảo toàn.

**MRP khác ATP:** MRP chủ yếu lập kế hoạch cân đối cung–cầu vật tư theo horizon và thông số nguồn; ATP kiểm tra khả năng cam kết cung ứng theo logic phân bổ/khả dụng phục vụ đơn hàng. Một ngoại lệ MRP biến mất **không tự động chứng minh** ATP hoặc lịch giao khách đã đạt. Với sản xuất ràng buộc công suất, cần tiếp tục đối chiếu capacity planning/production scheduling; MRP vật tư không bảo đảm mọi máy đều có slot trống.

```mermaid
flowchart TD
    A[Phát hiện exception hoặc PAB âm] --> B[Chốt material, plant, MRP area và mốc dữ liệu]
    B --> C[Đối chiếu từng requirement và receipt theo ngày khả dụng]
    C --> D{Thiếu theo số lượng, ngày hay cả hai?}
    D --> E[Kiểm tra BOM, master, lịch và chứng từ nguồn]
    E --> F{Dữ liệu sai?}
    F -- Có --> G[Sửa có kiểm soát và cập nhật chứng từ]
    F -- Không --> H[Đề xuất expedite, chuyển kho hoặc đổi lịch]
    G --> I[Chạy lại MRP và tính PAB]
    H --> I
    I --> J{Đủ vật tư đúng ngày và phương án khả thi?}
    J -- Không --> E
    J -- Có --> K[Phê duyệt, xác nhận thực thi và theo dõi]
```

## 7. Liên hệ các phân hệ và tác động nghiệp vụ

| Phân hệ/bộ phận | Việc cần phối hợp | Bằng chứng cần lưu |
|---|---|---|
| **PP / Production Planning** | Lệnh nào phải dừng/dời, định mức nào được dùng, sản lượng có thể chạy, ngày xuất component. | Planned/production order, BOM và lịch sản xuất trước/sau. |
| **MM / Procurement** | Ngày giao đã xác nhận, lượng mở, khả năng giao nhanh, đổi supplier và thủ tục thay đổi PO. | PO, xác nhận nhà cung cấp, lịch giao và lịch sử thay đổi. |
| **MM / Inventory và Logistics** | Tồn nào được phép xuất, chuyển kho có kịp không, GR/QM processing khi nào hoàn thành. | Stock status, chứng từ material movement, inbound/transfer, ngày khả dụng. |
| **SD / Sales** | Thành phẩm có giao đúng hạn không; có cần cam kết lại với khách hay ưu tiên đơn nào. | Sales order, lịch giao đã cam kết, kết quả kiểm tra khả dụng theo quy trình. |
| **CO/FI** | Chi phí mua/vận tải khẩn, tăng ca, tồn dư; hạch toán thực tế phát sinh tại bước nào. | Quyết định chi phí, chứng từ mua hàng, goods movement, hóa đơn và bút toán khi đã phát sinh. |

**Phân biệt kế hoạch và ghi sổ:** một planned order, exception hoặc mô phỏng thay đổi ngày giao thường **không tự tạo bút toán FI/CO**. Giá trị và bút toán phải đối chiếu với các nghiệp vụ thực thi thực sự phát sinh như nhận/xuất kho, xác nhận sản xuất, ghi nhận chi phí và hóa đơn theo cấu hình. Khi chi phí thiếu hàng được nêu trong báo cáo, cần tách **chi phí ước tính** khỏi **chi phí đã hạch toán**.

## 8. Tiêu chí kiểm tra phương án khắc phục

| Tiêu chí | Câu hỏi xác nhận | Ví dụ bằng chứng |
|---|---|---|
| Phạm vi đúng | Đang phân tích cùng vật tư, plant, MRP area, đơn vị, horizon và cut-off? | Snapshot stock/requirements và lần chạy MRP. |
| Nhu cầu đúng | BOM và ngày xuất component có phản ánh sản xuất dự kiến? | BOM hiệu lực, lệnh, reservation và ngày công đoạn. |
| Nguồn cung khả thi | Số lượng còn mở, nhà cung cấp/plant nguồn và trạng thái cam kết đã xác minh? | PO confirmation, tồn nguồn, planned order và quyết định chuyển đổi. |
| Ngày khả dụng đúng | Hàng qua hết vận chuyển, nhận hàng, kiểm định trước lúc cần sử dụng? | Lịch giao/GR, calendar, bước xử lý kho/QM. |
| Không che giấu thiếu hàng | PAB không âm trước ngày cần, hoặc ngoại lệ được xác nhận và phê duyệt rõ? | Dòng thời gian trước/sau và báo cáo shortage. |
| Không gây thiếu mới | Việc kéo sớm, chia lô hoặc điều chuyển có làm plant/đơn khác thiếu? | Cân đối toàn nguồn và lịch sử kế hoạch liên quan. |
| Có khả năng thực thi | Công suất, lot size, ngày lệnh, người duyệt, chi phí và SLA phù hợp? | Xác nhận từ PP, Procurement, Warehouse, Sales và Controlling. |

### Mẫu biên bản phân tích ngoại lệ

```text
Material: RM-510                    Plant: PL-1000
Đơn vị: kg                         Ngày phân tích: 10/03/2027
Nguồn chứng cứ: stock/requirements + PO và lệnh liên quan
Exception: ghi nguyên văn mã/nội dung trên hệ thống thực tế
Nhu cầu: 40 kg ngày 16/03; 200 kg ngày 17/03
Nguồn khả dụng đến hết 17/03: 80 kg
Số thiếu đúng hạn ngày 17/03: 160 kg
PO mở: 120 kg, vendor giao 17/03, khả dụng 18/03
Nguyên nhân: receipt khả dụng trễ; đồng thời thiếu tổng lượng 40 kg
               kể cả nếu kéo được PO 120 kg về kịp 17/03
Phương án: (1) xác nhận PO khả dụng 17/03 + chuyển thêm 40 kg;
           hoặc (2) chuyển 160 kg đủ hạn;
           hoặc (3) thay đổi lịch/lot size có phê duyệt.
Rủi ro: dừng lệnh, giao FG muộn, phí vận tải khẩn và thiếu hàng
        tại plant nguồn khi điều chuyển.
Chủ xử lý: PP phối hợp Procurement, Warehouse, Quality, Sales
Xác nhận: PO/transfer/lịch mới + MRP chạy lại + PAB đúng thời điểm
```

Không điền sẵn mã SAP exception giả định; khi làm bài thực hành, ghi **nguyên văn mã và nội dung của hệ thống đang sử dụng**, tránh áp dụng nhầm giữa hệ thống hoặc phiên bản.

## 9. Sai lầm thường gặp

1. **Chỉ xem tổng cung theo tháng:** không phát hiện nguồn cung đến sau ngày cần cấp vật tư.
2. **Đọc ngày vendor giao như ngày hàng sử dụng được:** bỏ qua GR processing, quality inspection hoặc vận chuyển nội bộ.
3. **Tưởng một reschedule giải quyết toàn bộ shortage:** dời PO đúng ngày nhưng tổng lượng vẫn thiếu, như 40 kg trong ví dụ.
4. **Nhầm projected negative balance với tồn âm thực tế:** không điều tra backlog, dời lệnh hoặc dừng sản xuất.
5. **Không phân biệt planned order với PO firm:** giả định nguồn cung đề xuất đã được xác nhận.
6. **Đổi lead time/BOM để xóa thông điệp:** làm mất bằng chứng của giới hạn thực tế và tạo rủi ro cho kỳ sau.
7. **Không rà các nhu cầu khác khi điều chuyển:** giải quyết plant đích nhưng làm plant nguồn thiếu hàng.
8. **Không kiểm tra kết quả sau rerun:** exception biến mất vì nhu cầu bị dời, trong khi đơn thành phẩm trễ hạn và chi phí tăng.
9. **Coi MRP là kiểm tra đủ năng lực và cam kết khách:** bỏ qua capacity, ATP, thứ tự ưu tiên đơn và quy trình xác nhận thực tế.

## 10. Bài tự kiểm tra

Hãy dùng dữ liệu mục 4, tự tính trước khi xem lời giải:

1. Nếu PO 120 kg vẫn chỉ khả dụng vào 18/03, tồn khả dụng cho lệnh `FG-310` sau khi cấp 40 kg cho reservation 16/03 là bao nhiêu? Ngày 17/03 thiếu bao nhiêu?
2. Nếu nhà cung cấp đồng ý để PO 120 kg **khả dụng đúng ngày 17/03**, tổng lượng vẫn thiếu bao nhiêu trước khi sản xuất đủ 100 chiếc?
3. Nếu có 160 kg từ kho khác nhưng hàng chỉ khả dụng ngày 18/03, phương án đó có cứu được lịch cấp vật tư ngày 17/03 không?
4. Nếu không có receipt trước 17/03 và cho phép sản xuất một phần ở định mức 2 kg/chiếc, tối đa bao nhiêu thành phẩm có thể được cấp nguyên liệu ngày 17/03, sau khi giữ đủ 40 kg cho lệnh khác?
5. Vì sao biến mất thông điệp reschedule in sau khi dời lệnh `FG-310` sang ngày 19/03 chưa đủ để kết luận phương án đạt yêu cầu?

**Đáp án tự đối chiếu:** (1) 40 kg còn lại, thiếu 160 kg cho 200 kg yêu cầu. (2) 40 kg thiếu, vì 80 − 40 + 120 = 160 kg. (3) Không; ngày khả dụng vẫn sau thời điểm cần. (4) 20 chiếc, vì còn 40 kg / 2 kg mỗi chiếc, nếu lô nhỏ và điều kiện kỹ thuật cho phép. (5) Phải kiểm tra năng lực, vật tư đủ ngày mới, ngày giao thành phẩm, cam kết khách, ràng buộc khác và chi phí; một message mất đi chưa bảo đảm quy trình sản xuất thành công.

**Kết quả cần đạt trong thực hành SAP Functional:** người học chỉ kết luận exception đã được xử lý khi có thể chỉ ra **dòng nhu cầu gây thiếu**, **số lượng thiếu vào ngày nào**, **receipt thực sự khả dụng khi nào**, **nguyên nhân đã được chứng minh**, **biện pháp đã được chủ sở hữu xác nhận**, và **kế hoạch sau cập nhật đáp ứng đồng thời sản xuất, logistics, giao hàng và kiểm soát chi phí**.
