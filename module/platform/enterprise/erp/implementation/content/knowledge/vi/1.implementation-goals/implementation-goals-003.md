# Phạm vi theo quy trình, phân hệ, đơn vị, địa điểm và nhóm người dùng

> **Chương:** Mục tiêu triển khai  
> **Học phần:** ERP_IMPLEMENTATION — Lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; bao gồm tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

1. Phân biệt năm chiều xác định phạm vi ERP: **quy trình nghiệp vụ, phân hệ hệ thống, đơn vị tổ chức, địa điểm vận hành và nhóm người dùng**.
2. Lập **ma trận phạm vi** chỉ rõ tổ hợp nào được triển khai, tổ hợp nào chưa triển khai, ranh giới đầu vào/đầu ra và giai đoạn áp dụng.
3. Nhận diện các công việc xuyên suốt thường bị bỏ sót: dữ liệu, tích hợp, phân quyền, báo cáo, kiểm thử, đào tạo và chuyển đổi vận hành.
4. Chuyển phạm vi thành yêu cầu, trách nhiệm, kế hoạch kiểm thử và tiêu chí nghiệm thu; quản lý thay đổi phạm vi có kiểm soát.

## 2. Vì sao phải xác định phạm vi theo nhiều chiều?

ERP nối các nghiệp vụ của doanh nghiệp thành những luồng dữ liệu và kiểm soát chung. Một công ty có thể tuyên bố “triển khai phân hệ Mua hàng” nhưng cách diễn đạt đó chưa trả lời được:

- Mua hàng bắt đầu từ **đề nghị mua** hay chỉ từ **đơn đặt hàng**? Có bao gồm nhập kho, đối chiếu hóa đơn và công nợ phải trả không?
- Áp dụng cho pháp nhân, phòng ban và kho nào? Quy trình mua hàng cho nguyên vật liệu có khác mua dịch vụ không?
- Nhân viên nào tạo chứng từ, cấp nào phê duyệt, ai được sửa giá hoặc hủy đơn?
- Dữ liệu nhà cung cấp, hàng tồn, đơn mua dở dang được lấy từ đâu và kiểm tra như thế nào?
- Các bước đó có chạy ngay tại lần go-live đầu tiên, hay thuộc giai đoạn sau?

Nếu chỉ xác nhận danh sách phân hệ, hai bên có thể hiểu khác nhau về khối lượng cấu hình, phát triển, chuyển dữ liệu, đào tạo và nghiệm thu. **Phạm vi triển khai là một tập hợp các luồng nghiệp vụ cụ thể được thực hiện bởi những nhóm người dùng cụ thể, trên các đơn vị và địa điểm xác định, bằng những khả năng hệ thống xác định, trong một giai đoạn xác định.**

Có thể biểu diễn một phần tử phạm vi như sau:

**S = (P, M, O, L, U, G)**, trong đó:

| Ký hiệu | Chiều phạm vi | Câu hỏi cốt lõi |
|---|---|---|
| **P** | Process — Quy trình | Nghiệp vụ nào, từ sự kiện bắt đầu đến kết quả cuối cùng nào? |
| **M** | Module — Phân hệ | Phân hệ hoặc chức năng nào hỗ trợ các bước nghiệp vụ? |
| **O** | Organization — Đơn vị | Pháp nhân, chi nhánh, bộ phận hay trung tâm trách nhiệm nào tham gia? |
| **L** | Location — Địa điểm | Trụ sở, nhà máy, cửa hàng, kho hoặc địa điểm làm việc nào áp dụng? |
| **U** | User group — Nhóm người dùng | Vai trò nào thao tác, duyệt, kiểm soát và xem dữ liệu? |
| **G** | Giai đoạn | Có trong đợt go-live nào, triển khai sau hay ngoài phạm vi? |

Năm chiều đầu tiên quyết định **ai làm việc gì, ở đâu, thuộc đơn vị nào và trên chức năng nào**; chiều giai đoạn giúp lập kế hoạch. Không phải mọi tổ hợp có thể tạo từ sáu chiều đều thuộc phạm vi: phải xác nhận **từng tổ hợp có ý nghĩa nghiệp vụ**, kể cả ngoại lệ.

## 3. Hiểu đúng từng chiều phạm vi

### 3.1. Theo quy trình: xác định điểm đầu, điểm cuối và biến thể

Nên mô tả quy trình theo các cấp:

| Cấp | Nội dung | Ví dụ mua hàng |
|---|---|---|
| L0 — Chuỗi giá trị | Nhóm hoạt động lớn của doanh nghiệp | Vận hành chuỗi cung ứng |
| L1 — Quy trình đầu cuối | Luồng tạo ra một kết quả nghiệp vụ hoàn chỉnh | Procure-to-Pay (P2P), từ nhu cầu mua đến thanh toán |
| L2 — Quy trình con | Các chặng có trách nhiệm riêng | Yêu cầu mua, phê duyệt, đặt hàng, nhận hàng, ghi nhận hóa đơn |
| L3 — Hoạt động/ngoại lệ | Bước thao tác, quy tắc, trường hợp lệch chuẩn | Hàng nhận thiếu, hóa đơn lệch giá, trả lại nhà cung cấp |

**Quy trình đầu cuối** quan trọng hơn danh sách màn hình. Ví dụ P2P liên quan mua hàng, kho và tài chính; Order-to-Cash (O2C) liên quan bán hàng, kho và công nợ; Record-to-Report (R2R) bao trùm hạch toán và khóa sổ. Một phân hệ có thể hỗ trợ nhiều quy trình, và một quy trình thường đi qua nhiều phân hệ.

Với mỗi quy trình thuộc phạm vi, cần ghi tối thiểu:

- **Điểm khởi đầu / kết thúc:** sự kiện kích hoạt, chứng từ đầu vào, kết quả đầu ra và người nhận kết quả.
- **Biến thể:** mua hàng trong nước/nhập khẩu, bán nội địa/xuất khẩu, hàng hóa/dịch vụ, kho trung tâm/kho nhà máy… nếu thực tế có áp dụng.
- **Đường đi chuẩn và ngoại lệ:** phê duyệt vượt hạn mức, hủy/sửa đơn, hàng trả, tạm dừng, chứng từ sai kỳ.
- **Quy tắc kiểm soát:** hạn mức, tách nhiệm vụ, đối chiếu ba bên, kỳ kế toán, truy vết thao tác.
- **Hệ thống và ranh giới:** bước thực hiện trong ERP, bước ở ứng dụng khác và điểm trao đổi dữ liệu.

Việc nói “có P2P” nhưng không nói có **thanh toán** hay không là một lỗ hổng phạm vi: nếu go-live chỉ đến ghi nhận công nợ, cần ghi rõ điểm kết thúc tạm thời đó.

### 3.2. Theo phân hệ: xác định chức năng, cấu hình và liên kết

Phân hệ thường gặp gồm Tài chính — Kế toán (Finance/GL/AP/AR), Mua hàng (Procurement), Bán hàng (Sales), Kho — Tồn kho (Inventory/WMS), Sản xuất (Manufacturing/MRP), Nhân sự (HR/HCM) và các chức năng báo cáo, phê duyệt, quản trị dữ liệu.

Đừng đồng nhất tên phân hệ với phạm vi đầy đủ của sản phẩm. Chẳng hạn:

- “Có Finance” có thể chỉ bao gồm sổ cái và công nợ, **chưa** bao gồm tài sản cố định, hợp nhất báo cáo hay tính giá thành.
- “Có Inventory” chưa tự động bao gồm quản lý vị trí ô kệ, quét mã vạch, kiểm kê bằng thiết bị cầm tay hay quản lý lô/hạn dùng.
- “Có Sales” chưa đồng nghĩa với triển khai CRM, cổng bán hàng trực tuyến hoặc tối ưu vận tải.

Hãy xác nhận **chức năng cụ thể**, cấu hình chuẩn, phần cần mở rộng, báo cáo cần có và phụ thuộc liên phân hệ. Khi lựa chọn giải pháp và khảo sát fit-gap, mỗi khả năng được đối chiếu với nhu cầu nghiệp vụ; chênh lệch phải có quyết định xử lý: đổi quy trình, cấu hình, mở rộng, tích hợp, thực hiện thủ công có kiểm soát hoặc hoãn.

### 3.3. Theo đơn vị: xác định cấu trúc pháp lý và trách nhiệm

“Đơn vị” có thể mang nhiều nghĩa và cần phân biệt rõ:

| Loại đơn vị | Ảnh hưởng đến ERP |
|---|---|
| **Pháp nhân/công ty** | Sổ sách, thuế, hóa đơn, đơn vị tiền tệ, giao dịch nội bộ và báo cáo pháp định |
| **Chi nhánh/đơn vị kinh doanh** | Doanh thu, chi phí, chỉ tiêu quản trị và phân quyền theo đơn vị |
| **Phòng ban** | Người đề xuất, chủ quy trình, cấp duyệt và phân bổ ngân sách |
| **Trung tâm chi phí/lợi nhuận** | Cấu trúc hạch toán, ngân sách và báo cáo quản trị |

Nếu triển khai cho nhiều pháp nhân, phải xác nhận có hay không các nghiệp vụ **liên công ty**, thanh toán hộ, mua tập trung, báo cáo hợp nhất. Chỉ có cùng thương hiệu hoặc cùng cơ cấu tập đoàn không có nghĩa mọi pháp nhân đều go-live. Trên ma trận phạm vi, dùng mã đơn vị thống nhất với cơ cấu tổ chức và dữ liệu chủ.

### 3.4. Theo địa điểm: xác định nơi phát sinh giao dịch và điều kiện vận hành

Địa điểm có thể là trụ sở, nhà máy, kho, cửa hàng, trung tâm phân phối hoặc địa điểm làm việc từ xa. Với mỗi nơi, xác nhận các điểm khác biệt:

- Loại giao dịch phát sinh: mua, nhập/xuất/chuyển kho, sản xuất, giao hàng, thu tiền, kiểm kê.
- Hạ tầng: kết nối mạng, thiết bị quét mã, máy in tem/chứng từ, số lượng thiết bị và ca làm việc.
- Đặc thù vận hành: kho nhiều vị trí, vận hành ngoài giờ, quy định chứng từ, thời điểm chốt sổ.
- Địa điểm nằm trong phạm vi **cấu hình**, **chuyển dữ liệu**, **đào tạo**, **UAT**, **cutover** và **hỗ trợ tại hiện trường** hay không.

Phân biệt **đơn vị** với **địa điểm**: một pháp nhân có nhiều kho; một địa điểm có thể phục vụ nhiều đơn vị. Cần chỉ rõ đơn vị nào **sở hữu tồn kho và chứng từ** tại địa điểm đó.

### 3.5. Theo nhóm người dùng: xác định vai trò và phạm vi dữ liệu

Nhóm người dùng là các **vai trò nghiệp vụ**, không chỉ số lượng tài khoản hay tên phòng ban:

| Nhóm vai trò | Nhiệm vụ điển hình | Câu hỏi phân quyền cần làm rõ |
|---|---|---|
| Người lập chứng từ | Tạo yêu cầu mua, đơn bán, phiếu nhập/xuất | Được tạo chứng từ cho đơn vị/kho nào? |
| Người phê duyệt | Duyệt giao dịch theo cấp, hạn mức và loại chứng từ | Ai duyệt khi vắng mặt? Có được tự duyệt chứng từ mình tạo? |
| Người thực hiện tại kho/nhà máy | Nhận hàng, điều chuyển, xác nhận sản lượng | Có được sửa số lượng, vị trí, lô hay ngày hạch toán? |
| Kế toán/kiểm soát | Đối chiếu, ghi sổ, khóa kỳ, xem báo cáo | Có quyền điều chỉnh chứng từ nguồn không? |
| Quản trị vận hành | Quản lý cấu hình, người dùng, hỗ trợ sự cố | Quyền nâng cao được cấp, giám sát và thu hồi thế nào? |
| Người xem báo cáo | Theo dõi KPI, báo cáo quản trị | Chỉ xem dữ liệu của đơn vị nào, ở mức tổng hợp hay chi tiết? |

Đầu ra của chiều này là **danh sách vai trò và ma trận quyền** theo thao tác (xem/tạo/sửa/duyệt/hủy/ghi sổ/xuất dữ liệu) và theo phạm vi dữ liệu (pháp nhân, bộ phận, kho, công trình…). Áp dụng nguyên tắc **quyền tối thiểu** và **phân tách nhiệm vụ** (Segregation of Duties — SoD). Số người dùng cũng là đầu vào để ước tính giấy phép, thiết bị, tải hệ thống, số lớp đào tạo và nhân sự hỗ trợ go-live.

## 4. Ma trận phạm vi: nơi năm chiều gặp nhau

Một **scope register** hoặc **ma trận phạm vi** cần có mã duy nhất để liên kết khảo sát, thiết kế, kiểm thử và nghiệm thu. Một hàng thường biểu diễn **một luồng nghiệp vụ hoặc biến thể cụ thể** được triển khai trong một nhóm tổ hợp đơn vị–địa điểm–vai trò có chung cách vận hành.

### Ví dụ giả định: Công ty Nam Việt

Giả sử doanh nghiệp có **một pháp nhân**, các bộ phận Mua hàng, Bán hàng, Kế toán, Kho vận, Sản xuất và ba địa điểm: **trụ sở Hà Nội (HN)**, **nhà máy Bắc Ninh (BN)**, **kho Bình Dương (BD)**. Đợt 1 nhằm chuẩn hóa mua hàng, bán hàng, tồn kho và ghi nhận tài chính; chức năng lập kế hoạch và thực hiện sản xuất được dự kiến cho đợt 2. Đây là **tình huống minh họa**, không phải dữ liệu của một dự án thực tế.

| Mã phạm vi | Quy trình / ranh giới | Phân hệ hỗ trợ | Đơn vị tham gia | Địa điểm áp dụng | Vai trò chính | Quyết định |
|---|---|---|---|---|---|---|
| SC-01 | Đề nghị mua → duyệt → đơn mua → nhập hàng → đối chiếu hóa đơn → ghi công nợ; **chưa tự động hóa lệnh thanh toán** | Procurement, Inventory, AP | Mua hàng, Kho vận, Kế toán | HN, BN, BD (theo bước nghiệp vụ) | Người mua, cấp duyệt, thủ kho, kế toán công nợ | **Trong đợt 1** |
| SC-02 | Đơn bán → giữ/xuất hàng → giao hàng → lập hóa đơn → ghi công nợ phải thu; xử lý trả hàng theo quy tắc được duyệt | Sales, Inventory, AR | Bán hàng, Kho vận, Kế toán | HN, BN, BD (theo bước nghiệp vụ) | Nhân viên bán, thủ kho, kế toán doanh thu | **Trong đợt 1** |
| SC-03 | Nhập, xuất, chuyển kho BN ↔ BD, kiểm kê và đối soát số lượng/tồn giá trị | Inventory, Finance | Kho vận, Kế toán | BN, BD | Thủ kho, kế toán kho, người duyệt | **Trong đợt 1** |
| SC-04 | Hạch toán GL từ AP/AR/kho, đối chiếu tài khoản và khóa kỳ; chưa gồm hợp nhất nhiều pháp nhân | Finance/GL, AP, AR | Kế toán | HN; dữ liệu nguồn từ BN, BD | Kế toán tổng hợp, trưởng bộ phận | **Trong đợt 1** |
| SC-05 | Quản lý BOM, lệnh sản xuất, cấp phát nguyên vật liệu và xác nhận thành phẩm | Manufacturing/MRP, Inventory | Sản xuất, Kho vận | BN | Kế hoạch sản xuất, quản đốc, thủ kho | **Dự kiến đợt 2** |
| SC-06 | Tính lương và quản lý hồ sơ nhân sự | HR/HCM | Nhân sự | Tất cả | HR, nhân viên | **Ngoài phạm vi dự án này** |

**Cách đọc ma trận:** SC-01 không ngụ ý mọi vai trò dùng mọi phân hệ ở cả ba địa điểm. Ví dụ, nhân viên mua hàng tại HN lập đơn, thủ kho tại BN hoặc BD xác nhận nhận hàng, kế toán tại HN ghi công nợ. Các bước và vị trí thực tế cần được định nghĩa trong lưu đồ chi tiết và ma trận quyền. SC-05 chỉ là định hướng đợt 2; nó **không được tính là cam kết nghiệm thu đợt 1**.

Để tránh một hàng quá rộng, tách thêm các **biến thể** khi cần, ví dụ SC-01A mua hàng hóa có nhập kho và SC-01B mua dịch vụ không qua kho. Gắn mã phiên bản, người xác nhận và ngày phê duyệt cho từng phiên bản ma trận.

### Ví dụ phân rã một dòng thành yêu cầu và phép thử

Với **SC-01**, có thể tạo chuỗi truy vết:

~~~text
SC-01 (P2P cho HN/BN/BD trong đợt 1)
  ├─ REQ-P2P-01: Đơn mua vượt hạn mức phải được duyệt đúng cấp.
  │    └─ UAT-P2P-01: Kiểm tra hạn mức, cấp duyệt, từ chối và người vắng mặt.
  ├─ REQ-P2P-02: Nhận hàng cập nhật tồn kho đúng mã hàng, kho và đơn vị tính.
  │    └─ UAT-P2P-02: Kiểm tra nhận đủ, nhận thiếu và nhận nhiều lần.
  ├─ REQ-P2P-03: Hóa đơn mua phải đối chiếu với PO và hàng thực nhận.
  │    └─ UAT-P2P-03: Kiểm tra khớp, lệch giá, lệch số lượng và chặn ghi sổ.
  └─ DATA-P2P-01: Nhà cung cấp, hàng hóa, đơn mua còn mở phải được đối soát.
       └─ REC-P2P-01: Báo cáo tổng số bản ghi và chênh lệch sau nạp dữ liệu.
~~~

Mỗi mã yêu cầu phải dẫn về ít nhất một quyết định phạm vi. Khi thiết kế và kiểm thử, người quản lý dự án xác định được vì sao một chức năng được xây dựng, nhóm nào sử dụng và bằng chứng nào cho phép nghiệm thu.

## 5. Phạm vi chức năng luôn kéo theo phạm vi công việc xuyên suốt

Khi một luồng nằm trong phạm vi, cần xác định các hạng mục hỗ trợ để nó **chạy được trong vận hành thực tế**. Ma trận năm chiều là khung chính; các nội dung sau là lớp kiểm soát đi kèm, không phải hạng mục “tự động có” chỉ vì đã chọn phân hệ.

| Hạng mục | Những gì phải xác định | Đầu ra/bằng chứng |
|---|---|---|
| **Dữ liệu và di chuyển dữ liệu** | Đối tượng dữ liệu chủ, giao dịch mở, số dư đầu kỳ, lịch sử cần truy cập; nguồn, người làm sạch và quy tắc chuyển đổi | Danh mục dữ liệu, mapping, kết quả nạp thử, báo cáo đối soát có người ký |
| **Tích hợp** | Ứng dụng bên ngoài, chiều trao đổi, tần suất, mã liên kết, xử lý lỗi, quyền sở hữu dữ liệu | Danh mục giao diện, đặc tả và biên bản kiểm thử liên hệ thống |
| **Quyền và kiểm soát** | Vai trò, quyền theo đơn vị/kho, phê duyệt, SoD, nhật ký kiểm toán | Role matrix, kết quả kiểm thử quyền và phê duyệt |
| **Báo cáo/chứng từ** | Mẫu hóa đơn, phiếu nhập/xuất, báo cáo tồn kho, công nợ, quản trị; chỉ tiêu và người xem | Danh mục báo cáo, mẫu được duyệt và số liệu đối chiếu |
| **Kiểm thử** | Luồng liên phòng ban, trường hợp ngoại lệ, tải, tích hợp, kiểm thử dữ liệu và quyền | Kịch bản SIT/UAT, kết quả chạy, danh sách lỗi và mức độ chấp nhận |
| **Đào tạo và thay đổi** | Nhóm người dùng, nội dung theo vai trò, tài liệu, lịch đào tạo, quy trình hỗ trợ | Danh sách đào tạo, tài liệu hướng dẫn, xác nhận sẵn sàng |
| **Chuyển đổi (cutover)** | Thời điểm đóng hệ thống cũ, đóng băng dữ liệu, nạp cuối, đối soát, mở giao dịch và phương án quay lui | Kế hoạch cutover, checklist, biên bản quyết định go/no-go |
| **Hỗ trợ sau go-live** | Kênh tiếp nhận, phân loại sự cố, chủ sở hữu, thời gian phản hồi và thời điểm bàn giao vận hành | Mô hình hypercare, nhật ký vấn đề, tiêu chí kết thúc hỗ trợ tăng cường |

**Ví dụ về phạm vi bị thiếu:** Nếu SC-03 bao gồm chuyển kho BN ↔ BD nhưng dự án không chuẩn bị mã kho, tồn đầu kỳ, quyền người duyệt và kịch bản nhận thiếu hàng, luồng chuyển kho chưa thể nghiệm thu trọn vẹn dù màn hình xuất chuyển đã hoạt động.

**Ranh giới dữ liệu cần nói rõ:** di chuyển số dư và chứng từ đang mở khác với di chuyển toàn bộ lịch sử nhiều năm. Một dự án có thể đưa tồn đầu kỳ, công nợ, đơn mua/bán mở vào ERP mới và duy trì hệ thống cũ ở chế độ chỉ đọc để tra cứu lịch sử, nếu cách đó được phê duyệt, hợp pháp và có kế hoạch duy trì truy cập. Không mặc định mọi dữ liệu đều phải di chuyển.

## 6. Cách xác lập và chốt phạm vi trong dự án ERP

### Bước 1 — Gắn phạm vi với mục tiêu triển khai

Nêu kết quả kinh doanh cần đạt: giảm nhập liệu lặp lại, kiểm soát mua hàng, nhìn thấy tồn kho liên địa điểm, rút ngắn khóa sổ hay chuẩn hóa báo cáo. Mỗi kết quả cần **chỉ số đo** và người chịu trách nhiệm xác nhận; ví dụ thời gian hoàn tất khóa sổ, tỷ lệ chứng từ đi qua phê duyệt điện tử, mức chênh lệch đối soát tồn kho.

Các mục tiêu không tự động mở rộng phạm vi. Nếu mục tiêu là “tồn kho tập trung”, cần chỉ rõ những kho nào, loại hàng nào, báo cáo nào và thời điểm phải cập nhật.

### Bước 2 — Thu thập hiện trạng từ đúng chủ thể

Kết hợp phỏng vấn chủ quy trình, workshop liên phòng ban, quan sát tại địa điểm và xem chứng từ/luồng hệ thống hiện hành. Lập danh sách đơn vị, kho, nhóm vai trò, hệ thống liên quan, khối lượng giao dịch và những khác biệt theo nơi vận hành.

Không chỉ hỏi quản lý phòng ban. Người trực tiếp nhập liệu, phê duyệt, nhận hàng, xử lý trả hàng và khóa sổ thường phát hiện các ngoại lệ mà quy trình cấp cao chưa mô tả. Ghi nhận quy trình **AS-IS** và thiết kế đích **TO-BE** để tránh cấu hình lại nguyên trạng những bước thủ công không cần thiết.

### Bước 3 — Lập ma trận và đánh dấu ranh giới

Với từng dòng, ghi rõ:

1. Mã phạm vi, quy trình, sự kiện bắt đầu, điểm kết thúc và ngoại lệ chính.
2. Chức năng/phân hệ, đơn vị sở hữu giao dịch, địa điểm và vai trò liên quan.
3. Trạng thái **In scope — đợt X**, **Deferred — đợt sau**, **Out of scope**, hoặc **Pending decision** (chưa quyết định).
4. Dữ liệu, tích hợp, báo cáo, thiết bị và yêu cầu phi chức năng thiết yếu.
5. Giả định, phụ thuộc, người chịu trách nhiệm, bằng chứng nghiệm thu và phiên bản quyết định.

**Pending decision không phải một cam kết triển khai.** Những điểm còn treo ảnh hưởng ngân sách hoặc kiến trúc phải được giải quyết trước khi chốt baseline; nếu buộc phải tiếp tục theo giả định, cần ghi người duyệt giả định, mốc quyết định và tác động khi giả định sai.

### Bước 4 — Đánh giá chênh lệch và khả năng triển khai

Đối chiếu từng dòng phạm vi với khả năng của ERP được chọn: đáp ứng chuẩn, cần cấu hình, cần thay đổi nghiệp vụ, cần mở rộng hoặc tích hợp. Đánh giá cùng lúc pháp lý, dữ liệu, quyền truy cập, độ sẵn sàng của từng địa điểm và năng lực người dùng.

Ví dụ, việc đưa kho BD vào đợt 1 có thể đòi hỏi hạ tầng quét mã, dữ liệu vị trí lưu trữ và một phương án vận hành khi mạng gián đoạn. Nếu nguồn lực không đủ, cần trình phương án rút phạm vi hoặc chia đợt có kiểm soát, nêu rõ ảnh hưởng đến quy trình và báo cáo chung.

### Bước 5 — Chốt baseline với người có thẩm quyền

Một bộ **scope baseline** thường bao gồm bản mô tả phạm vi, ma trận đã duyệt, danh sách ngoại lệ/loại trừ, sơ đồ quy trình TO-BE cấp phù hợp, danh sách giao diện và dữ liệu, phạm vi báo cáo, cấu trúc tổ chức/địa điểm, vai trò người dùng, tiêu chí nghiệm thu, giả định và phụ thuộc.

Chủ quy trình xác nhận tính đúng nghiệp vụ; đại diện đơn vị/địa điểm xác nhận khả năng áp dụng; IT/kiến trúc xác nhận ranh giới kỹ thuật; chủ dự án và nhà tài trợ chấp thuận cam kết về nguồn lực, thời gian, ngân sách. Cần lưu **phiên bản, ngày phê duyệt và người phê duyệt** để làm chuẩn quản lý thay đổi.

### Bước 6 — Kiểm soát thay đổi sau khi chốt

Khi có đề nghị thêm cửa hàng, thêm phân hệ, thêm luồng trả hàng hoặc thêm người có quyền duyệt, lập yêu cầu thay đổi với:

- Lý do và mục tiêu kinh doanh; dòng phạm vi hiện hành bị ảnh hưởng.
- Tác động đến **cả năm chiều** và các hạng mục dữ liệu, tích hợp, quyền, báo cáo, UAT, đào tạo, cutover.
- Ước lượng chi phí, tiến độ, năng lực nguồn lực, rủi ro và các phương án.
- Người quyết định theo cơ chế quản trị dự án; cập nhật baseline **chỉ sau khi được duyệt**.

Ví dụ “thêm kho thứ tư” không chỉ là tạo một mã kho. Nó có thể kéo theo kiểm kê đầu kỳ, phân quyền, dữ liệu tồn, thiết bị tại kho, luồng giao nhận, đào tạo và lịch cutover khác.

## 7. Từ phạm vi đến trách nhiệm và nghiệm thu

Ma trận phạm vi phải được nối vào kế hoạch công việc và phân quyền quyết định. Với mỗi luồng nghiệp vụ, nên có một **process owner** chịu trách nhiệm cuối cùng về tính đúng của quy trình, các **key user** đại diện nơi vận hành, nhóm triển khai chịu trách nhiệm cấu hình/tích hợp và PM điều phối phụ thuộc liên phòng ban.

| Vai trò dự án | Trách nhiệm đối với phạm vi |
|---|---|
| Nhà tài trợ / ban chỉ đạo | Duyệt mục tiêu, baseline và các thay đổi lớn ảnh hưởng ngân sách hoặc mốc go-live |
| Process owner | Chốt biến thể nghiệp vụ, quy tắc kiểm soát và tiêu chí chấp nhận quy trình |
| Đại diện đơn vị/địa điểm, key user | Xác nhận giao dịch thực tế, dữ liệu và ngoại lệ; tham gia UAT, đào tạo |
| Kiến trúc sư giải pháp / nhóm triển khai | Liên kết quy trình với phân hệ, cấu hình, tích hợp, dữ liệu, quyền và thiết kế kỹ thuật |
| IT, bảo mật và nhóm dữ liệu | Xác nhận hạ tầng, vận hành, bảo mật, chất lượng và đối soát dữ liệu |
| Quản lý dự án (PM) | Duy trì ma trận, truy vết thay đổi, phụ thuộc, quyết định và bằng chứng nghiệm thu |

### Tiêu chí nghiệm thu cần kiểm chứng được

Tránh tiêu chí như “Phân hệ Mua hàng hoạt động tốt”. Thay bằng mô tả có thể quan sát và kiểm tra:

- **Nghiệp vụ:** Người mua tạo đơn; người duyệt đúng cấp quyết định; kho nhận đủ/thiếu hàng; kế toán đối chiếu hóa đơn và ghi nhận công nợ theo quy tắc đã duyệt.
- **Đơn vị/địa điểm:** Mỗi kho trong phạm vi thực hiện được giao dịch được phân công và báo cáo tồn kho theo đúng chủ sở hữu.
- **Quyền:** Người không có quyền không được phê duyệt hoặc xem chứng từ của đơn vị ngoài phạm vi; trường hợp xung đột nhiệm vụ được kiểm soát.
- **Dữ liệu:** Mã hàng, nhà cung cấp, số dư và chứng từ mở đã nạp được đối soát theo cách thức và ngưỡng sai lệch do doanh nghiệp phê duyệt.
- **Liên phòng ban và tích hợp:** SIT/UAT bao quát đường đi chuẩn lẫn ngoại lệ quan trọng; lỗi nghiêm trọng đã được xử lý hoặc có chấp thuận xử lý kèm biện pháp kiểm soát.
- **Sẵn sàng go-live:** Người dùng đã được đào tạo, quyền được cấp đúng, cutover thử được xác nhận, các điểm không thể quay lui đã được đánh giá và có chủ sở hữu hỗ trợ.

Mỗi tiêu chí cần liên kết **mã phạm vi → mã yêu cầu → kịch bản kiểm thử → kết quả/bằng chứng → người xác nhận**. Ngưỡng chấp nhận cụ thể (ví dụ chênh lệch số dư, số lượng lỗi được phép còn mở, thời gian phản hồi) phải do dự án thống nhất theo rủi ro nghiệp vụ, không lấy một tỷ lệ tùy ý làm chuẩn chung.

## 8. Những nhầm lẫn thường gặp

| Nhầm lẫn | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chọn phân hệ đồng nghĩa triển khai mọi chức năng của phân hệ | Phát sinh yêu cầu ngoài dự kiến, khó chốt nghiệm thu | Liệt kê chức năng và giới hạn đến cấp quy trình con/ngoại lệ phù hợp |
| Một phòng ban đồng nghĩa một địa điểm | Bỏ sót giao dịch thực tế tại kho, nhà máy hoặc chi nhánh | Dùng hai chiều đơn vị và địa điểm riêng biệt |
| Tất cả người dùng có cùng quyền | Rủi ro lộ dữ liệu, tự phê duyệt và sai sót khó truy vết | Xây role matrix theo thao tác và phạm vi dữ liệu; kiểm thử SoD |
| Chỉ kiểm thử từng màn hình hoặc từng phân hệ | Luồng P2P/O2C đứt khi chuyển phòng ban | Kiểm thử đầu cuối theo ma trận phạm vi, gồm cả ngoại lệ |
| Chưa quyết định nhưng coi như đã trong phạm vi | Tranh chấp thời hạn, chi phí và kỳ vọng | Quản lý Pending decision với chủ sở hữu và hạn xử lý |
| Di chuyển toàn bộ lịch sử được xem là đương nhiên | Tăng rủi ro dữ liệu, chi phí và thời gian cutover | Chốt đối tượng, khoảng thời gian, cách tra cứu lịch sử và tiêu chí đối soát |
| Giai đoạn sau bị hiểu là bắt buộc có trong go-live hiện tại | Sai tiêu chí nghiệm thu và kế hoạch đào tạo | Tách rõ phạm vi theo từng đợt và quyết định đầu tư của mỗi đợt |

## 9. Tự kiểm tra qua một tình huống

**Tình huống:** Công ty Nam Việt đã chốt SC-03 cho hai kho BN và BD ở đợt 1. Sau khi UAT bắt đầu, bộ phận bán hàng đề nghị đưa thêm **kho thuê ngoài tại Đà Nẵng** vào đợt 1, vì khách hàng mới cần giao hàng tại miền Trung.

**Câu hỏi:** Có thể chỉ thêm mã kho và coi đây là cấu hình nhỏ không? Những chiều phạm vi nào cần xem xét?

**Gợi ý tự đối chiếu:**

1. **Địa điểm:** kho Đà Nẵng là địa điểm mới, cần kiểm tra kết nối, ca làm, chứng từ và trách nhiệm vận hành.
2. **Đơn vị:** ai sở hữu hàng và chịu trách nhiệm số lượng, giá trị tồn kho tại kho thuê ngoài?
3. **Quy trình:** có thêm nhập/xuất/chuyển kho, giao hàng, trả hàng, kiểm kê, xác nhận với đối tác kho hay không?
4. **Phân hệ/tích hợp:** có cần giao diện với hệ thống kho thuê ngoài, API hoặc trao đổi tệp? Có tác động đến báo cáo và hạch toán?
5. **Nhóm người dùng:** ai nhập/xác nhận/duyệt, đối tác có tài khoản ERP hay giao dịch qua tích hợp, quyền xem dữ liệu tới đâu?
6. **Giai đoạn và công việc xuyên suốt:** đánh giá dữ liệu đầu kỳ, kiểm thử, đào tạo, cutover, hỗ trợ và tác động lịch go-live. Lập đề nghị thay đổi, ước lượng tác động, chờ cấp có thẩm quyền quyết định.

Vì yêu cầu mở rộng nhiều chiều và có thể ảnh hưởng vận hành liên phòng ban, **không thể tự coi đây là thay đổi cấu hình nhỏ** khi chưa có đánh giá tác động.

## 10. Checklist hoàn thành phạm vi

Trước khi chuyển sang thiết kế chi tiết và triển khai, nhóm dự án nên xác nhận:

- [ ] Mỗi quy trình có điểm đầu/cuối, đường đi chuẩn, ngoại lệ quan trọng và chủ quy trình.
- [ ] Chức năng/phân hệ thuộc phạm vi được mô tả đủ chi tiết để khảo sát fit-gap và ước lượng.
- [ ] Pháp nhân, đơn vị, địa điểm, vai trò và phạm vi dữ liệu đã có mã và người xác nhận.
- [ ] Các tổ hợp **quy trình × phân hệ × đơn vị × địa điểm × nhóm người dùng** được ghi trong ma trận, kèm giai đoạn triển khai.
- [ ] Danh mục **trong phạm vi, ngoài phạm vi, hoãn triển khai và còn chờ quyết định** có ranh giới rõ ràng.
- [ ] Dữ liệu, tích hợp, phân quyền, báo cáo, kiểm thử, đào tạo, cutover và hỗ trợ được gắn với dòng phạm vi tương ứng.
- [ ] Điều kiện nghiệm thu có thể kiểm tra được, được truy vết đến yêu cầu và có người xác nhận.
- [ ] Scope baseline được phê duyệt và có quy trình đánh giá, duyệt, cập nhật khi phát sinh thay đổi.

**Điểm cốt lõi:** Phạm vi ERP chỉ đủ rõ khi trả lời đồng thời **làm quy trình nào, bằng chức năng nào, cho đơn vị nào, tại địa điểm nào, với vai trò người dùng nào và trong đợt nào**. Từ đó mới có cơ sở đáng tin cậy để lập kế hoạch, triển khai, kiểm thử và nghiệm thu.
