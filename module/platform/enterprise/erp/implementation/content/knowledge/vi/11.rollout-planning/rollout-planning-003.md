# Chia wave theo phụ thuộc nghiệp vụ và mức sẵn sàng dữ liệu trong triển khai ERP

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao các đợt triển khai ERP (*rollout waves*) phải được chia theo phụ thuộc nghiệp vụ và readiness, thay vì chỉ theo ngày dự kiến hoặc phòng ban.
2. Vẽ sơ đồ phụ thuộc giữa quy trình, phân hệ, pháp nhân, dữ liệu, giao diện và kiểm soát.
3. Phân biệt điều kiện tiên quyết bắt buộc (*hard dependency*) với phụ thuộc có thể xử lý bằng kiến trúc chuyển tiếp (*soft dependency*).
4. Đánh giá mức sẵn sàng dữ liệu, xác định dữ liệu trọng yếu, lỗi chặn triển khai, kết quả migration rehearsal và tiêu chí đối soát.
5. Chia wave nền tảng, pilot, mở rộng và wave tiếp theo một cách khả thi; xác định điều kiện chuyển từ wave dự kiến sang wave được phê duyệt.
6. Thiết kế phương án cùng tồn tại hệ thống cũ–mới, cutover, go/no-go, rollback, hypercare và kiểm thử liên phòng ban.
7. Lập bảng ưu tiên, tính điểm readiness minh họa và điều chỉnh kế hoạch khi dữ liệu một đơn vị chậm hơn dự kiến.

## 1. Wave là gì trong chương trình triển khai ERP?

**Rollout wave** là một đợt chuyển một tập phạm vi nghiệp vụ xác định sang sử dụng giải pháp ERP theo kế hoạch được phê duyệt, có điều kiện sẵn sàng, phương án chuyển đổi, đội chịu trách nhiệm và tiêu chí ổn định riêng.

Trong phạm vi **ERP_IMPLEMENTATION**, triển khai ERP không chỉ là bật phần mềm. Mỗi wave gắn với lựa chọn giải pháp, xử lý fit-gap, tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử xuyên phòng ban, chuyển đổi hệ thống, nghiệm thu và hỗ trợ sau go-live. Nếu chỉ xếp lịch “tháng 1 tài chính, tháng 2 kho, tháng 3 mua hàng” mà không xét các phụ thuộc giao dịch, doanh nghiệp dễ tạo ra trạng thái dữ liệu nửa cũ nửa mới, thiếu người đối soát hoặc không thể hoàn tất một quy trình.

Một wave cần được mô tả bằng:

- **Ranh giới:** pháp nhân, nhà máy, kho, đơn vị, quy trình, phân hệ, người dùng và dữ liệu nào được chuyển.
- **Đầu vào:** dữ liệu chủ, quy trình tiền nhiệm, hệ thống nguồn, cấu hình, quyền, kiểm soát và đội dự án cần sẵn.
- **Đầu ra:** giao dịch nào phải chạy được end-to-end và số liệu nào phải đối soát.
- **Gate:** những điều kiện phải đạt trước khi cho phép triển khai thực tế.
- **Cutover:** lịch chốt, chuyển dữ liệu, bật/tắt giao diện và khôi phục khi gặp sự cố.
- **Hypercare:** chủ hỗ trợ, cách phát hiện lỗi, mức ổn định cần đạt và điều kiện bàn giao.
- **Phụ thuộc wave khác:** năng lực nào của wave này phải ổn định để wave sau có thể hoạt động.

### Wave khác phase, sprint và release

| Khái niệm | Ý nghĩa | Có nhất thiết là mốc go-live nghiệp vụ? |
|---|---|---|
| Phase | Giai đoạn phân tích, thiết kế, xây dựng, thử nghiệm | Không |
| Sprint | Vòng phát triển và kiểm chứng chức năng | Không |
| Release | Phiên bản phần mềm, cấu hình hay tích hợp được đưa lên môi trường | Không nhất thiết |
| Rollout wave | Phạm vi nghiệp vụ/người dùng chuyển sang cách vận hành mới | Thường có mốc go-live; wave chuẩn bị nền tảng có thể chưa |
| Cutover | Hoạt động đóng luồng cũ và chuyển giao sang luồng mới | Là một hoạt động trong wave |
| Hypercare | Hỗ trợ tăng cường khi wave bắt đầu vận hành | Sau mốc kích hoạt nghiệp vụ |

Chương trình có thể gọi **Wave 0** là đợt chuẩn bị nền tảng dùng chung mà chưa phát sinh giao dịch nghiệp vụ. Cần nói rõ đây là **wave hạ tầng/nền tảng**, không đánh đồng việc hoàn thành Wave 0 với nghiệm thu toàn bộ ERP.

## 2. Vì sao phải ưu tiên phụ thuộc nghiệp vụ?

Phần lớn quy trình ERP nối nhiều phòng ban. Xét luồng mua hàng đến thanh toán:

~~~text
Yêu cầu mua hàng
  -> phê duyệt hạn mức và ngân sách
  -> phát đơn mua (PO)
  -> nhận hàng hoặc nghiệm thu dịch vụ
  -> tiếp nhận hóa đơn
  -> đối chiếu PO - nhận hàng - hóa đơn
  -> công nợ và thanh toán
  -> hạch toán vào sổ cái
~~~

Nếu mua hàng chuyển sang ERP mới nhưng kho, kế toán vẫn ở hệ cũ, phải giải quyết các câu hỏi:

- PO nằm ở hệ nào? Ai được tạo và sửa?
- Phiếu nhận hàng có được gửi lại ERP mua hàng đúng hạn, đúng mã và chống ghi trùng không?
- Kế toán công nợ có truy được PO và phiếu nhận để đối chiếu không?
- Pháp nhân, thuế, nhà cung cấp, đơn vị tính và mã vật tư có thống nhất?
- Khi giao diện hỏng, ai chịu trách nhiệm, có thể xử lý lại bằng chứng nào?
- Khi hai hệ đều ghi nhận một giao dịch, cách tránh bút toán hoặc tồn kho bị tính hai lần là gì?

Đó là lý do phương án **chia theo một lát cắt nghiệp vụ end-to-end** thường ít rủi ro hơn phương án cắt ngang theo các màn hình rời rạc. Tuy nhiên, không phải lúc nào cũng phải triển khai toàn chuỗi cùng ngày: có thể tách nếu đã thiết kế và kiểm thử phương án chuyển tiếp với owner, kiểm soát và thời hạn rõ ràng.

### Các chiều chia wave thường gặp

| Cách chia | Thích hợp khi | Điểm dễ bỏ sót |
|---|---|---|
| Theo pháp nhân | Đơn vị có sổ, chính sách và đội nghiệp vụ tương đối độc lập | Liên công ty, báo cáo hợp nhất, master dùng chung |
| Theo nhà máy/kho | Hoạt động sản xuất/kho có thể khoanh vùng | Chuyển kho, MES/WMS, lô và giá thành |
| Theo địa lý | Nhiều chi nhánh, yêu cầu đào tạo/hỗ trợ theo cụm | Chính sách địa phương, hệ thống tập trung |
| Theo quy trình | Có thể chốt giao dịch end-to-end như P2P hoặc O2C | Tồn và tài chính dùng chung với quy trình khác |
| Theo module | Phải chuẩn bị các năng lực nền tảng theo thứ tự | Giao dịch nửa mới nửa cũ và tích hợp tạm |
| Theo mức readiness | Có đơn vị làm sạch dữ liệu và sẵn sàng vận hành trước | Chọn nơi dễ làm nhưng không giúp tạo nền tảng chung |
| Theo mô hình lai | Phụ thuộc và mức sẵn sàng khác nhau giữa các đơn vị | Tăng độ phức tạp governance và coexistence |

Không có một mô hình mặc định áp dụng cho mọi doanh nghiệp. Cần mô tả rõ **pháp nhân + quy trình + tập dữ liệu + hệ thống + người dùng** thay vì chỉ đặt tên wave bằng phòng ban.

## 3. Phân loại phụ thuộc trước khi lên lịch

### Phụ thuộc nghiệp vụ

Ví dụ: hóa đơn mua hàng cần PO/biên bản nhận nếu chính sách yêu cầu đối chiếu ba chiều; sản xuất cần BOM, vật tư và quy tắc nhập thành phẩm; báo cáo tài chính cần sổ cái, công nợ và kỳ hạch toán xác định.

### Phụ thuộc dữ liệu

Ví dụ: nhập PO mở cần nhà cung cấp, mã hàng, đơn vị tính, tổ chức mua, thuế; nhập tồn theo lô cần kho, trạng thái QC, mã lô; chuyển WIP cần lệnh sản xuất, định mức và giá trị đang dở dang.

### Phụ thuộc tích hợp và nền tảng

Ví dụ: ERP phải nhận sự kiện WMS/MES, chuyển trạng thái phê duyệt từ cổng ngoài, kết nối ngân hàng, dùng dịch vụ danh tính và phân quyền, lưu audit trail và có hàng chờ lỗi đủ kiểm soát.

### Phụ thuộc vận hành và kiểm soát

Ví dụ: chủ quy trình xác nhận UAT, kế toán đối soát số dư, data owner duyệt mapping, người dùng được đào tạo, đội hỗ trợ trực và kế hoạch rollback/khôi phục được phê duyệt.

### Hard và soft dependency

| Loại | Bản chất | Ví dụ | Cách quản lý |
|---|---|---|---|
| **Hard dependency** | Thiếu thì bước sau không thể hoạt động hợp lệ/an toàn theo thiết kế | Không có chart of accounts và sổ đích để ghi công nợ | Hoàn tất trước; điểm cao không thể bù |
| **Soft dependency** | Có thể tách nếu có phương án chuyển tiếp được duyệt | ERP mới phát PO, WMS cũ nhận qua giao diện đủ kiểm soát | Ghi SLA, owner, đối soát, phí và ngày kết thúc |
| External dependency | Phụ thuộc đối tác, ngân hàng, nhà cung cấp hoặc nhà máy | Cửa sổ bảo trì dây chuyền, chứng nhận kết nối | Ghi mốc xác nhận, người theo dõi, phương án dự phòng |
| Resource dependency | Dùng chung nhân sự hoặc môi trường giới hạn | Một migration lead phục vụ hai cutover cùng lúc | Lập capacity plan và giãn lịch |

Một phụ thuộc không trở thành *soft* chỉ vì dự án muốn giữ ngày triển khai. **Phương án chuyển tiếp phải có bằng chứng về tính đúng nghiệp vụ, phân quyền, đối soát và khả năng hỗ trợ.**

## 4. Bản đồ phụ thuộc dạng đồ thị

Mỗi đơn vị triển khai (*deployment unit*) là một nút, và cạnh A → B có nghĩa **A phải đạt điều kiện đầu vào trước khi B có thể được kích hoạt**.

Để minh họa, một doanh nghiệp có hai pháp nhân Alpha và Beta, nhà máy tại Alpha:

- **FND:** dữ liệu và nền tảng dùng chung, mã danh mục, cấu trúc tài khoản, danh tính, quyền, khung tích hợp.
- **FIN-A:** tài chính Alpha.
- **INV-A:** tồn kho Alpha.
- **P2P-A:** mua–nhận–thanh toán Alpha.
- **MFG-A:** sản xuất Alpha.
- **FIN-B:** tài chính Beta.
- **P2P-B:** mua–nhận–thanh toán Beta.

~~~mermaid
flowchart TD
    F["FND - dữ liệu và nền tảng dùng chung"] --> FA["FIN-A"]
    F --> IA["INV-A"]
    F --> FB["FIN-B"]
    FA --> PA["P2P-A"]
    IA --> PA
    FA --> MA["MFG-A"]
    IA --> MA
    PA --> MA
    FB --> PB["P2P-B"]
~~~

Sơ đồ này **giả định** P2P-A dùng tồn và sổ kế toán trong ERP mới, còn MFG-A phụ thuộc mua nguyên liệu và tồn/giá thành của Alpha. Tại doanh nghiệp khác, cạnh có thể khác. Phải dựa trên thiết kế luồng, không suy từ tên module.

### Quy tắc xử lý đồ thị

1. Ghi rõ từng cạnh, loại hard/soft, bằng chứng và người có quyền xác nhận.
2. Phân biệt **năng lực đã cấu hình** với **năng lực đã vận hành ổn định**. Một số phụ thuộc yêu cầu ổn định sau hypercare chứ không chỉ deployed.
3. Nếu hai nút tạo vòng A → B → A, cần xem lại ranh giới wave, cách chia quy trình hoặc kiến trúc chuyển tiếp; không thể chỉ sắp theo ngày.
4. Các nút trong cùng một wave vẫn cần thứ tự chuẩn bị bên trong; không phải mọi module đều go-live độc lập.
5. Thứ tự topo hợp lệ mới chỉ giải bài toán **phụ thuộc**, chưa chứng minh dữ liệu hay nguồn lực đã sẵn.

## 5. Dữ liệu sẵn sàng nghĩa là gì?

Một wave có thể bị chặn vì dữ liệu dù phần mềm đã hoàn thiện. “Đã làm sạch 95% dòng” chưa đủ nếu 5% còn lại chứa toàn bộ công nợ ngoại tệ lớn hoặc lô nguyên vật liệu đang cấp cho lệnh đầu tiên.

### Các chiều đánh giá dữ liệu

| Chiều | Câu hỏi cần kiểm tra | Bằng chứng phù hợp |
|---|---|---|
| Completeness | Đủ đối tượng, dòng, trường, kỳ và phạm vi chưa? | Record count, danh sách thiếu |
| Validity | Giá trị đúng định dạng và quy tắc không? | Validation report |
| Accuracy | Giá trị có đúng với nguồn nghiệp vụ đã phê duyệt? | Chứng từ gốc, kiểm tra mẫu có nguồn |
| Uniqueness | Có mã khách hàng/nhà cung cấp/mã hàng bị trùng? | Duplicate report, quyết định gộp mã |
| Referential integrity | Mã cha–con, pháp nhân, kho, lô, tài khoản đều có ở đích? | Mapping và báo cáo khóa tham chiếu |
| Consistency | Cùng đối tượng có nghĩa giống nhau giữa các hệ? | Báo cáo so khớp và data dictionary |
| Timeliness | Dữ liệu được chốt đúng mốc, có delta từ snapshot đến cutover? | Snapshot ID, delta load log |
| Traceability | Có truy ngược bản ghi đích về nguồn và phép biến đổi? | Source ID, mapping version, run ID |
| Ownership | Ai chịu trách nhiệm sửa/duyệt ngoại lệ? | Data owner sign-off |
| Reconciliation | Số lượng, giá trị, số dư, trạng thái có khớp? | Báo cáo nguồn–đích có ký xác nhận |

Cần tách:

- **Master/reference data:** nhà cung cấp, khách hàng, item, UOM, kho, chart of accounts, tổ chức, thuế.
- **Open transactions:** PO mở, đơn bán đang xử lý, công nợ chưa thanh toán, lệnh sản xuất/WIP chưa đóng.
- **Opening balances:** tồn kho theo lô/trạng thái, số dư tài khoản, công nợ, giá trị WIP.
- **Historical data:** dữ liệu tra cứu và hồ sơ theo yêu cầu lưu trữ.
- **Delta data:** thay đổi phát sinh từ snapshot thử đến thời điểm chốt.

Nhập giao dịch mở mà thiếu master đối ứng sẽ tạo lỗi khóa tham chiếu hoặc sai đối tượng. Vì thế phải thiết kế **thứ tự nạp dữ liệu** theo đồ thị phụ thuộc riêng.

## 6. Chấm điểm readiness: công cụ ưu tiên, không phải giấy phép go-live

Một mô hình minh họa dùng thang **1–5** với bốn yếu tố:

| Thành phần | Trọng số | Ý nghĩa |
|---|---:|---|
| Q – Chất lượng dữ liệu | 30% | Đầy đủ, đúng, hợp lệ, không trùng theo nhu cầu |
| M – Mapping | 25% | Nguồn–đích rõ, quy tắc đổi mã/đơn vị có chủ và version |
| R – Khả năng đối soát | 25% | Có kiểm soát tổng và chi tiết, xử lý ngoại lệ |
| O – Ownership/sign-off | 20% | Chủ dữ liệu, người duyệt, bằng chứng xác nhận |
| **Tổng** | **100%** | Không bao gồm mọi readiness phi dữ liệu |

**Điểm dữ liệu = 0,30 × Q + 0,25 × M + 0,25 × R + 0,20 × O.**

Giả sử ngưỡng **4,0/5** để đưa unit vào danh sách *ứng viên wave*, đây chỉ là **quy tắc của bài tập**. Với dữ liệu tài chính, có thể cần đối soát đầy đủ theo loại tiền, pháp nhân, chứng từ và chính sách kế toán bất kể điểm cao. Với dữ liệu nhạy cảm, thiếu kiểm soát quyền không được dùng điểm mapping để bù.

### Hai tầng gate

**Tầng 1 — Bắt buộc:** Phải có bằng chứng đạt đối với dữ liệu trọng yếu, ràng buộc kiểm soát, phân quyền, tích hợp, UAT và cutover. Nếu không đạt, dừng hoặc xin quyết định xử lý hợp lệ đúng thẩm quyền.

**Tầng 2 — Xếp ưu tiên:** Các điểm readiness, nguồn lực, chi phí và rủi ro còn lại giúp chọn thứ tự giữa những phạm vi **đã vượt điều kiện bắt buộc**.

Tuyệt đối không dùng điểm số tổng để che một blocker về số dư hoặc khả năng chuyển đổi giao dịch mở.

## 7. Ví dụ tính readiness cho sáu unit ERP

*Tất cả số liệu dưới đây là giả định học tập, không phải dữ liệu thực tế hay ngưỡng chuẩn của nền tảng ERP.*

| Unit | Q | M | R | O | Điểm /5 | Nhận định ban đầu |
|---|---:|---:|---:|---:|---:|---|
| **FIN-A** | 5 | 5 | 5 | 4 | **4,80** | Ứng viên dữ liệu khá sẵn |
| **INV-A** | 4 | 4 | 5 | 4 | **4,25** | Ứng viên; xác minh tồn theo lô |
| **P2P-A** | 4 | 4 | 4 | 4 | **4,00** | Ứng viên; kiểm chứng PO/hóa đơn mở |
| **MFG-A** | 4 | 3 | 3 | 3 | **3,30** | Cần sửa BOM/routing/WIP |
| **FIN-B** | 4 | 3 | 2 | 3 | **3,05** | Chưa đủ đối soát tài chính |
| **P2P-B** | 3 | 2 | 2 | 2 | **2,30** | Cần làm sạch nhà cung cấp và PO mở |

Đối chiếu phép tính:

- FIN-A = 5×0,30 + 5×0,25 + 5×0,25 + 4×0,20 = **4,80**.
- INV-A = 4×0,30 + 4×0,25 + 5×0,25 + 4×0,20 = **4,25**.
- P2P-A = 4×0,30 + 4×0,25 + 4×0,25 + 4×0,20 = **4,00**.
- MFG-A = 4×0,30 + 3×0,25 + 3×0,25 + 3×0,20 = **3,30**.
- FIN-B = 4×0,30 + 3×0,25 + 2×0,25 + 3×0,20 = **3,05**.
- P2P-B = 3×0,30 + 2×0,25 + 2×0,25 + 2×0,20 = **2,30**.

**Diễn giải:** FIN-A, INV-A, P2P-A đáp ứng ngưỡng dữ liệu minh họa nhưng chưa được tự động cho go-live. MFG-A, FIN-B, P2P-B phải có kế hoạch remediation. Mức sẵn sàng thấp của Beta không tự động ngăn Alpha nếu nền tảng và luồng liên đơn vị đã được thiết kế/kiểm chứng phù hợp.

### Drill-down vào dữ liệu trọng yếu

| Unit | Đối tượng phải sẵn | Kiểm tra bắt buộc cần chốt |
|---|---|---|
| FIN-A | Sổ cái, tài khoản, số dư, công nợ | Số dư theo pháp nhân, tài khoản, chứng từ và loại tiền |
| INV-A | Item, kho, UOM, lô, trạng thái QC | Số lượng và giá trị theo mã–kho–lô–trạng thái |
| P2P-A | Vendor, PO mở, hóa đơn mở, hạn mức | Khóa tham chiếu và khả năng đối chiếu các chứng từ |
| MFG-A | BOM, routing, lệnh sản xuất/WIP mở | Hiệu lực định mức, sản lượng dở dang, chi phí theo lệnh |
| FIN-B | Công nợ ngoại tệ và sổ đầu kỳ | Số nguyên tệ, tỷ giá, quy đổi và kỳ chốt |
| P2P-B | Nhà cung cấp, PO mở, thuế, đơn vị | Mapping, trùng mã, dòng thiếu và chủ xác nhận |

Một điểm tổng cao có thể che một nhóm lỗi không được phép. Khi đó phải mở **blocker cụ thể theo đối tượng**, có owner và điều kiện giải quyết.

## 8. Từ đồ thị và readiness thành wave dự kiến

Kết hợp các phụ thuộc và điểm ở trên, phương án gợi ý là:

| Wave | Phạm vi | Lý do | Trạng thái |
|---|---|---|---|
| **W0 – Foundation** | FND: master chung, IAM/role, chart of accounts, tích hợp nền tảng, quy tắc đối soát | Điều kiện nền cho các phạm vi khác | Chỉ hoàn tất khi các gate FND đạt |
| **W1 – Alpha core** | FIN-A + INV-A + P2P-A | Điểm dữ liệu đủ ngưỡng minh họa; luồng mua–nhận–hạch toán có thể kiểm chứng cùng nhau | **Ứng viên**, chưa là cam kết go-live |
| **W2 – Mở rộng có điều kiện** | MFG-A và/hoặc FIN-B | MFG-A phụ thuộc Alpha core; FIN-B độc lập nghiệp vụ nhưng dữ liệu còn thiếu | Dự kiến, cần readiness và nguồn lực |
| **W3 – Beta P2P** | P2P-B | Cần FIN-B ổn định và dữ liệu nhà cung cấp/PO mở hoàn chỉnh | Dự kiến sau FIN-B |

**Lưu ý quan trọng:** Tên W2/W3 là **nhãn kế hoạch có điều kiện**, không phải lời khẳng định MFG-A và FIN-B đã sẵn sàng. Chỉ khi nghiệm thu dữ liệu, SIT/UAT, năng lực nhân sự và các cổng khác đạt mới có thể chốt ngày go-live.

### Khi một unit trễ hơn dự kiến

- Nếu MFG-A đạt gate và FIN-B chậm làm sạch công nợ, có thể xem xét **một W2 chỉ dành cho MFG-A**.
- Nếu FIN-B đạt và MFG-A còn sai BOM/WIP, có thể đưa FIN-B trước khi không có cạnh phụ thuộc nào bị vi phạm.
- Nếu Alpha core chưa ổn định, phải đánh giá lại MFG-A dù dữ liệu của MFG-A đã đạt điểm cao.
- Nếu FND đổi danh mục dùng chung, phải phân tích tác động lên các wave đã chạy và các wave chuẩn bị.

**Không “tự do đổi chỗ wave”** nếu cách thay đổi làm ảnh hưởng đường cơ sở dự án, hợp đồng, giới hạn hạ tầng hoặc quyền quyết định. Cần impact assessment và phê duyệt theo change control.

## 9. Tối ưu quy mô wave và chọn pilot

Một wave quá lớn tạo nhiều vấn đề đồng thời. Một wave quá nhỏ khiến doanh nghiệp phải duy trì quá lâu hàng loạt tích hợp tạm, giao dịch nửa cũ nửa mới và nhiều lần cutover.

### Nguyên tắc chọn pilot

- Có một hoặc vài luồng **end-to-end** đủ đại diện.
- Dữ liệu, quy trình và người dùng đã có khả năng đạt readiness được chứng minh.
- Có các trường hợp quan trọng về ngoại lệ, phân quyền, đa đơn vị, tích hợp và đối soát.
- Quy mô đủ để khoanh vùng lỗi và bố trí nhóm hypercare.
- Bản cấu hình, mapping, test và runbook sau pilot có thể dùng lại cho các wave sau.
- Có chủ quy trình và data owner hợp tác để giải thích sai lệch.

**Không chọn pilot chỉ vì “ít yêu cầu nên chắc chắn thành công”**; nếu hoàn toàn không có tích hợp, biến thể quyền và dữ liệu khó, bài học từ pilot ít giá trị để nhân rộng.

### Khi pilot hoàn thành phải học được gì?

1. Phương án migration nào có lỗi dữ liệu và mất bao nhiêu giờ đối soát?
2. Những điều kiện fit-gap nào thật sự chưa được chứng minh?
3. Quyền và SoD có đúng theo pháp nhân/người dùng thực không?
4. WMS/MES/CRM/bank có gửi trùng, chậm hoặc sai thứ tự không?
5. Đội hỗ trợ tự phát hiện và khắc phục lỗi được chưa?
6. Có yêu cầu nào làm thay đổi kiến trúc hoặc master chung?
7. Thời gian cutover, hypercare và mức phục hồi nào sát thực tế hơn giả định?

Nếu pilot phát hiện vấn đề ở bản mẫu dùng chung, cần cập nhật solution blueprint và **đánh giá lại wave chưa chạy**, không nhân rộng nguyên trạng.

## 10. Coexistence: hệ thống cũ và ERP mới cùng tồn tại

Khi Alpha chuyển trước, Beta còn ở hệ cũ. Cần có **ma trận system of record** cho từng đối tượng và giai đoạn.

| Đối tượng nghiệp vụ | Alpha trong W1 | Beta trước wave riêng | Kiểm soát chuyển tiếp |
|---|---|---|---|
| Sổ cái phát sinh | ERP mới | Hệ thống cũ | Đối soát và hợp nhất theo kỳ |
| PO và yêu cầu mua | ERP mới | Hệ thống cũ | Ranh giới mã, trạng thái và chủ ghi |
| Tồn kho | ERP mới | Hệ thống cũ | Điều chuyển liên công ty có giao diện/đối soát |
| Master nhà cung cấp dùng chung | Chủ dữ liệu FND theo thiết kế | Có cơ chế đồng bộ được duyệt | Một nguồn chính, tránh sửa xung đột |
| Phân quyền | Role ERP mới | Quyền hệ cũ | Kiểm tra quyền xuyên hệ thống |
| Báo cáo điều hành | Kết hợp hai nguồn có đối soát | Kết hợp hai nguồn có đối soát | Ngày chốt, provenance và chủ số liệu |

Ma trận là ví dụ, phải điều chỉnh theo kiến trúc và cấu trúc công ty thực.

### Với mỗi giao diện tạm phải biết

- Hệ thống phát sinh sự kiện và hệ thống nhận.
- Nguồn sự thật theo pháp nhân, đối tượng và thời kỳ.
- Transaction ID và cách chống xử lý trùng khi retry.
- Định nghĩa số giao dịch nguồn–đích phải khớp, đơn vị và kỳ chốt.
- Cách xử lý lỗi/hàng chờ, người có quyền sửa và thời hạn xử lý.
- Ngày kích hoạt, ngày dừng dự kiến, điều kiện tắt giao diện an toàn.
- Chi phí, SLA, nhóm vận hành và tác động tới các wave sau.

Không nên “nhập tay để thông luồng” khi bản tin lỗi vẫn đang chờ retry nếu không có cơ chế ngăn ghi trùng. Không được để một giao diện tạm không có owner tiếp tục chạy vô thời hạn sau wave cuối.

## 11. Kế hoạch migration riêng cho từng wave

Mỗi wave phải có danh sách đối tượng dữ liệu và **trình tự nạp**, vì các giao dịch mở phụ thuộc master và số dư đã tạo.

### Các bước tham khảo

1. Chốt data inventory, mapping, nguồn chuẩn và người sở hữu.
2. Profiling để xác định thiếu, trùng, sai giá trị, lỗi khóa tham chiếu.
3. Làm sạch và phê duyệt cách sửa với chủ dữ liệu.
4. Migration rehearsal với snapshot/version có thể tái hiện.
5. Nạp master và cấu trúc tổ chức trước các chứng từ phụ thuộc.
6. Nạp công nợ, PO/đơn bán mở, tồn/WIP theo chính sách cutover.
7. Đối chiếu **đúng ngày, pháp nhân, loại tiền, tài khoản, mã hàng, kho và lô**.
8. Lập kế hoạch delta từ snapshot tới thời điểm khóa giao dịch nguồn.
9. Nạp delta, tái đối soát, ký xác nhận dữ liệu trước khi bật giao dịch mới.
10. Giữ báo cáo run ID, lỗi, mapping version và quyền tra cứu hậu chuyển đổi.

### Các nhóm dữ liệu không thể kiểm bằng tổng cộng đơn giản

**Tồn kho:** nguồn và đích đều có 8.000 chiếc chưa chứng minh đúng nếu 100 chiếc bị ghi sang lô khác hoặc tồn bị cách ly thành tồn khả dụng. Cần số lượng và giá trị theo **pháp nhân–kho–SKU–lô–trạng thái**.

**Công nợ:** nguồn và đích khớp tổng VND nhưng sai **nguyên tệ USD**, tỷ giá, tài khoản hoặc đối tượng vẫn là lỗi. Đối soát theo chính sách kế toán đã phê duyệt.

**WIP:** tổng giá trị bằng nhau không đảm bảo mỗi lệnh, công đoạn, nguyên vật liệu và sản lượng dở dang khớp.

Đối với dữ liệu bị thiếu, phải ghi rõ đó là **blocker**, một ngoại lệ được phép với kiểm soát và người ký, hay dữ liệu lịch sử được chuyển sau. Không có ngưỡng chênh lệch chung cho mọi tổ chức.

## 12. Cổng sẵn sàng và go/no-go

Một bảng readiness thường có nhiều chiều ngoài dữ liệu:

| Gate | Điều kiện cần đạt | Chủ xác nhận |
|---|---|---|
| **G0 – Scope & dependencies** | Phạm vi và hard dependency được duyệt; giao diện tạm có thiết kế | PMO, process owner, kiến trúc |
| **G1 – Data** | Mapping, chất lượng, rehearsal, đối soát và ngoại lệ có chủ | Data owner, finance, migration lead |
| **G2 – Solution & controls** | Gap bắt buộc xử lý, quyền/SoD, các kiểm soát trọng yếu được thử | Solution lead, security/control owner |
| **G3 – SIT/UAT** | Kịch bản end-to-end, negative tests và retest đạt | Test lead, business owners |
| **G4 – Operations** | Tài khoản, đào tạo, runbook, giám sát, đội hỗ trợ đã sẵn | Change lead, IT operations |
| **G5 – Cutover** | Rehearsal đủ điều kiện, timeline và phương án khôi phục được duyệt | Cutover lead, finance, IT |
| **G6 – Go/no-go** | Tổng hợp các gate, rủi ro còn lại và quyết định hợp lệ | Cấp được ủy quyền/Steering committee |

Tên gate là ví dụ, doanh nghiệp có thể dùng số lượng và thuật ngữ khác. Điều bắt buộc là **mỗi gate có tiêu chí, bằng chứng, ngày, owner và người có quyền ký**.

Không xem phê duyệt thiết kế là nghiệm thu hoạt động. Không xem một kịch bản PASS trong demo là thay thế SIT/UAT. Không xem rủi ro đã ghi vào sổ là đã được chấp nhận; phải có đúng thẩm quyền và giới hạn.

### Những lỗi chặn go-live thường gặp

- Số dư công nợ không khớp theo tài khoản/đối tượng/loại tiền.
- Người dùng có thể tự duyệt hoặc truy cập trái phạm vi bắt buộc.
- Giao dịch WMS/MES/ERP ghi trùng mà không có cơ chế kiểm soát.
- Tồn chưa đạt chất lượng lại trở thành tồn khả dụng.
- Không có phương án xử lý lệnh, PO hoặc hóa đơn đang mở.
- Đội vận hành không thể phát hiện/tái xử lý lỗi khi nhà cung cấp không trực.
- Kịch bản cutover mất nhiều thời gian hơn cửa sổ được cấp và chưa có rollback.

Đối với ngoại lệ, phải xác định có được phép chấp nhận không, ai ký và biện pháp bù nào có hiệu lực. Không dùng câu “hầu hết đều ổn” để thay gate bắt buộc.

## 13. Ví dụ tính cửa sổ cutover và điểm dừng

Giả định W1 có **22 giờ ngừng chuyển giao**, các bước chạy tuần tự:

| Hoạt động | Thời gian giả định | Điểm kiểm tra |
|---|---:|---|
| Chốt giao dịch và trích xuất delta | 4 giờ | Snapshot ID, số giao dịch đang mở |
| Transform/mapping và validation | 3 giờ | Bộ dữ liệu đạt quy tắc |
| Nạp dữ liệu và xử lý lỗi nạp | 4 giờ | Load report và số lỗi |
| Đối soát nguồn–đích | 5 giờ | Counts, balances, lô/kho |
| Đổi routing, giao diện và quyền | 2 giờ | Interface và tài khoản thử |
| Smoke test và xác nhận | 2 giờ | Nghiệp vụ mẫu có audit |
| **Tổng tuần tự** | **20 giờ** | **Còn 2 giờ dự phòng** |

Cách tính: 4 + 3 + 4 + 5 + 2 + 2 = **20 giờ**. Trong cửa sổ 22 giờ chỉ còn **2 giờ buffer**. Nếu rollback cần 4 giờ thì không thể đợi tới giờ thứ 20 mới quyết định thất bại; phải xác định **điểm dừng sớm** dựa trên khối lượng công việc còn lại.

Khi đã phát sinh giao dịch thực trên ERP mới hoặc gửi giao dịch ra đối tác, **rollback không đơn giản là restore cơ sở dữ liệu**. Có thể cần forward recovery, xử lý các chứng từ đã phát ra và đối soát hai hệ thống. Cutover plan phải nêu quyền quyết định, điều kiện dừng, điều kiện khôi phục và trách nhiệm truyền thông.

## 14. Kiểm thử SIT/UAT theo wave và kiểm thử hồi quy giữa wave

### Bộ kịch bản gợi ý

| Test ID | Kịch bản | Bằng chứng kỳ vọng |
|---|---|---|
| W1-01 | PR → PO → nhận hàng → hóa đơn → công nợ | Quyền, số lượng, giá trị và sổ đúng |
| W1-02 | PO mở chuyển từ hệ cũ | Đúng vendor, mã, giá trị, số còn nhận |
| W1-03 | WMS gửi một sự kiện nhập hai lần | Một lần nhập có hiệu lực, log retry |
| W1-04 | Người dùng Alpha thử sửa chứng từ Beta | Bị từ chối, có audit |
| W1-05 | Công nợ ngoại tệ đầu kỳ | Nguyên tệ, tỷ giá, quy đổi đúng chính sách |
| W1-06 | Giao dịch liên công ty trong coexistence | Hai nguồn–đích đối soát đúng kỳ |
| W2-07 | MFG-A cấp vật tư, sản xuất, nhập TP | WIP, lô, sản lượng, giá thành khớp |
| W2-08 | MES gửi trùng báo hoàn thành | Không tăng sản lượng/nhập kho lần hai |
| W3-09 | P2P-B sau FIN-B go-live | Ghi công nợ và báo cáo đúng pháp nhân |

SIT tập trung luồng xuyên hệ thống, lỗi và kết quả dữ liệu; UAT xác nhận nghiệp vụ theo vai trò, quy tắc và trường hợp thực tế. Cả hai cần phiên bản môi trường, test data, expected vs actual, người xác nhận và liên kết defect.

### Khi W2 go-live phải xét hồi quy W1

Wave mới có thể thay routing API, mã pháp nhân, danh mục nhà cung cấp hoặc cơ chế báo cáo hợp nhất. Nếu thay đổi chạm đến Alpha đang chạy, phải kiểm tra lại các luồng W1 bị ảnh hưởng. Không coi “W1 đã nghiệm thu” là lý do bỏ qua regression của tích hợp/master dùng chung.

## 15. Lập kế hoạch nguồn lực và chuyển đổi tổ chức

| Nhóm | Công việc trong từng wave |
|---|---|
| PMO / program manager | Theo dõi graph phụ thuộc, quyết định, lịch, ngân sách, thay đổi |
| Chủ quy trình | Chốt to-be, cách xử lý ngoại lệ, UAT, điều kiện vận hành |
| Data owner/steward | Mapping, làm sạch, đối soát, ký dữ liệu |
| Migration/cutover lead | Load order, rehearsal, runbook và rollback |
| Architecture/integration lead | Thiết kế luồng mới–cũ, nguồn sự thật, giám sát |
| Security/control owner | Vai trò, SoD, quyền tích hợp, kiểm soát bắt buộc |
| Kế toán/tài chính | Đối soát sổ, công nợ, tồn và kỳ khóa |
| SIT/UAT lead | Test coverage, defect, regression, bằng chứng |
| Change/training lead | Đào tạo theo vai trò, truyền thông và hướng dẫn |
| IT operations/support | Giám sát, incident, hypercare, bàn giao |
| Nhà cung cấp/đối tác | Hỗ trợ cấu hình, khắc phục và tri thức kỹ thuật theo hợp đồng |

**Phụ thuộc nguồn lực là thật.** Nếu chỉ có một migration lead hoặc đội kế toán đối soát, hai cutover diễn ra đồng thời có thể không khả thi dù biểu đồ nghiệp vụ cho phép. Nên tạo lịch năng lực theo ngày/tuần, tránh khóa mốc go-live chỉ từ biểu đồ module.

### Đào tạo phải gắn với phạm vi wave

- Ai dùng ERP mới ngày đầu? Vai trò gì và công ty nào?
- Những bước nào vẫn ở hệ cũ?
- Giao dịch lỗi hoặc ngoại lệ được xử lý qua ai?
- Làm sao phân biệt tài khoản và dữ liệu giữa Alpha/Beta?
- Người dùng biết cách đối soát chứng từ trước/sau cutover không?
- Hướng dẫn có phù hợp cả luồng chuẩn và trường hợp bị từ chối không?

Người dùng được đào tạo chỉ là một phần của readiness; cần có thực hành với kịch bản và xác nhận cho các vai trò trọng yếu.

## 16. Hypercare và tiêu chí ổn định wave trước khi mở wave kế

Một wave không nên được coi là đủ ổn định chỉ vì hệ thống đã đăng nhập được hoặc ticket giảm trong một ngày. Theo dõi:

- Giao dịch ERP–WMS/MES/ngân hàng/CRM lỗi, thiếu, trùng và thời gian xử lý.
- Tồn kho, công nợ, sổ cái và giá thành có đối soát theo kỳ.
- Người dùng bị chặn quyền hợp lệ/không hợp lệ; lỗi SoD và workflow.
- Số PO, hóa đơn, lệnh sản xuất và chứng từ đang treo.
- Lỗi không có runbook hoặc chỉ chuyên gia phát triển mới xử lý được.
- Tình trạng đào tạo bổ sung, tài liệu hỗ trợ và người sở hữu.

Tiêu chí thoát hypercare do chương trình chốt, ví dụ các lỗi chặn đã xử lý, đối soát đạt, giám sát vận hành hoạt động, phần còn lại có owner/điều kiện được duyệt. Không có một số ngày hypercare chuẩn cho mọi tổ chức.

Nếu MFG-A phải phụ thuộc vào FIN-A và INV-A **đang vận hành ổn định**, W2 chỉ được kích hoạt sau khi điều kiện ổn định được chứng minh; việc W1 đã bấm nút go-live chưa đủ.

## 17. Theo dõi readiness bằng dashboard có bằng chứng

| Chỉ số | Ý nghĩa và lưu ý |
|---|---|
| Hard dependencies đạt | Số điều kiện đã xác nhận / tổng điều kiện của wave |
| Dataset sign-off | Tập dữ liệu trọng yếu có ký đối soát / tổng tập bắt buộc |
| Dữ liệu lỗi còn mở | Số dòng, giá trị, pháp nhân, loại tiền và mức tác động |
| SIT/UAT critical PASS | Test critical đạt theo bằng chứng / tổng test critical |
| Defect nghiêm trọng | Số lỗi high/critical, độ tuổi và blocker |
| User readiness | Vai trò/người dùng thực hành và được xác nhận / tổng bắt buộc |
| Cutover rehearsal variance | Thời gian thực tế so với runbook, bước đường găng |
| Integration reconciliation | Sự kiện nguồn–đích khớp theo kỳ và trạng thái |
| Hypercare incidents | Số ticket, độ nghiêm trọng, thời gian giải quyết |
| Temporary interfaces | Giao diện tạm, owner, SLA và ngày tắt |

Mọi tỷ lệ phải có **mẫu số, kỳ đo và nguồn**. Tỷ lệ chuyển dữ liệu 99,9% có thể vẫn không đạt nếu 0,1% là các chứng từ có tác động vật chất trọng yếu. Dashboard không thể thay lời xác nhận của người có thẩm quyền.

## 18. Những rủi ro khi chia wave và cách phòng tránh

| Sai lầm / rủi ro | Hệ quả | Cách khắc phục |
|---|---|---|
| Chia theo phòng ban không xét end-to-end | Nhiều thao tác và giao diện tạm | Vẽ luồng nghiệp vụ, điểm giao, hệ thống nguồn |
| Tính điểm readiness thay cho dữ liệu đối soát | Sai sổ/tồn vẫn được bật | Gate bắt buộc theo số liệu trọng yếu |
| Xem phụ thuộc hard như soft để giữ ngày | Bật phân hệ khi nền chưa sẵn | Phê duyệt kiến trúc chuyển tiếp hoặc dời wave |
| Tồn/master cùng được sửa ở hai hệ | Mã và giá trị không nhất quán | System of record theo pháp nhân và thời kỳ |
| Pilot quá dễ | Không phát hiện ngoại lệ của wave sau | Chọn pilot có tính đại diện và trường hợp khó |
| Pilot quá lớn | Lỗi khó khoanh vùng | Cân bằng quy mô với khả năng hỗ trợ và phục hồi |
| Không kiểm tra lệnh/PO/hóa đơn mở | Giao dịch mất hoặc trùng ở cutover | Open-transaction migration & reconciliation |
| Mở wave mới khi wave trước chưa ổn | Tích lũy sự cố và nợ dữ liệu | Exit criteria hypercare, regression |
| Dùng cùng đội cutover cho hai nơi cùng giờ | Trễ đối soát và không đủ hỗ trợ | Capacity plan, xếp thứ tự |
| Không có cơ chế retry và chống trùng | Bút toán/tồn bị ghi hai lần | Transaction ID, log và đối soát |
| Giả định rollback chỉ là restore dữ liệu | Không xử lý giao dịch đã phát sinh bên ngoài | Điểm dừng sớm, forward recovery, rehearsal |
| Quên tắt giao diện tạm | Tăng nợ kỹ thuật, rủi ro phân quyền | Registry, owner và ngày chấm dứt |
| Không cập nhật tài liệu sau pilot | Lặp lại cùng lỗi ở wave sau | Bài học, blueprint, regression và training |

## 19. Hồ sơ quyết định chia wave

Bản ghi quyết định phải lưu **lý do lựa chọn thứ tự**, giả định, phạm vi và người phê duyệt. Ví dụ minh họa:

~~~yaml
decisionId: "DEC-ROL-003"
decisionType: "ROLLOUT_WAVE_PLAN"
status: "PENDING_APPROVAL"
service: "ERP_IMPLEMENTATION"
entities: ["Alpha", "Beta"]
deploymentUnits:
  - "FND"
  - "FIN-A"
  - "INV-A"
  - "P2P-A"
  - "MFG-A"
  - "FIN-B"
  - "P2P-B"
proposedWaves:
  W0: ["FND"]
  W1: ["FIN-A", "INV-A", "P2P-A"]
  W2Conditional: ["MFG-A", "FIN-B"]
  W3Conditional: ["P2P-B"]
hardDependencies:
  - "FND -> FIN-A, INV-A, FIN-B"
  - "FIN-A + INV-A -> P2P-A"
  - "FIN-A + INV-A + P2P-A -> MFG-A"
  - "FIN-B -> P2P-B"
evidence:
  - "DEP-GRAPH-V1"
  - "DATA-READINESS-V1"
  - "MIGRATION-RECONCILIATION"
  - "SIT-UAT-RESULTS"
conditions:
  - "Tất cả hard dependencies của wave đạt"
  - "Dữ liệu, đối soát và control gates có sign-off"
  - "Cutover rehearsal và phương án khôi phục được duyệt"
limitations:
  - "MFG-A, FIN-B và P2P-B chưa có ngày go-live cam kết"
decisionAuthority: "Cấp có quyền theo điều lệ dự án"
~~~

Đây là **dữ liệu minh họa**, không phải file cần chạy. Trạng thái *PENDING_APPROVAL* được dùng có chủ ý: có đề xuất nhưng **chưa có quyết định hợp lệ**. Khi được duyệt, bổ sung ngày, cấp ký, hiệu lực, bản đồ phụ thuộc và bằng chứng đúng phiên bản.

### Truy vết đề xuất

~~~text
Yêu cầu quy trình và dữ liệu
          |
          v
Danh mục unit + đồ thị phụ thuộc
          |
          +--> Hồ sơ readiness, mapping, reconciliation
          +--> Sổ fit-gap, rủi ro và quyết định thiết kế
          |
          v
DEC-ROL-003: quyết định thứ tự wave
          |
          v
Kế hoạch W0/W1/W2/W3 theo điều kiện
          |
          +--> SIT/UAT và regression
          +--> Migration rehearsal, cutover runbook
          +--> SoD, security, user training
          |
          v
Go/no-go theo wave
          |
          v
Hypercare, vận hành và điều kiện mở wave sau
~~~

Nếu phạm vi, cấu trúc dữ liệu hoặc phụ thuộc thay đổi, phải đánh giá lại các liên kết; không sửa ngược lịch sử quyết định như thể phương án mới đã được chọn từ đầu.

## 20. Mẫu checklist cuộc họp wave readiness

~~~text
WAVE ID / TÊN / PHÁP NHÂN / NHÀ MÁY:
QUY TRÌNH, PHÂN HỆ, NGƯỜI DÙNG TRONG PHẠM VI:
NGÀY MỤC TIÊU / NGÀY ĐÃ ĐƯỢC DUYỆT (NẾU CÓ):
BUSINESS OWNER / DATA OWNER / TECH/CUTOVER LEAD:
HARD DEPENDENCIES VÀ BẰNG CHỨNG:
SOFT DEPENDENCIES / GIAO DIỆN TẠM / OWNER / NGÀY DỪNG:
DATASET TRỌNG YẾU, NGUỒN, MAPPING VERSION:
READINESS SCORE VÀ CÁC GATE ĐỘC LẬP:
LỖI DỮ LIỆU CHƯA ĐÓNG / PHẠM VI / GIÁ TRỊ:
MIGRATION REHEARSAL / SOURCE-TARGET RECONCILIATION:
FIT-GAP, DEFECT HIGH/CRITICAL, QUYẾT ĐỊNH NGOẠI LỆ:
SIT/UAT / NEGATIVE TEST / NGƯỜI XÁC NHẬN:
PHÂN QUYỀN, SoD, TÀI KHOẢN TÍCH HỢP:
ĐÀO TẠO, USER READINESS VÀ TRUYỀN THÔNG:
CUTOVER WINDOW, THỜI LƯỢNG, ĐIỂM DỪNG, ROLLBACK:
RUNBOOK, SUPPORT, MONITORING VÀ HYPERCARE:
GO/NO-GO, CẤP DUYỆT VÀ BẰNG CHỨNG:
RỦI RO ẢNH HƯỞNG WAVE SAU / OWNER / NGÀY RÀ SOÁT:
~~~

Một cuộc họp readiness nên trả lời trực tiếp:

- Unit nào chưa thể hoạt động do hard dependency?
- Dữ liệu nào đã đối soát, dữ liệu nào chỉ mới “nhập được”?
- Luồng nào còn nối hai hệ và cách xử lý khi giao diện tạm bị lỗi?
- Những lỗi bắt buộc nào vẫn mở, ai được quyền chấp nhận ngoại lệ nếu chính sách cho phép?
- Đội vận hành tự xử lý giao dịch lỗi được chưa?
- Có đủ thời gian, người trực và cửa sổ rollback thực tế không?
- Wave mới có gây regression cho wave đang chạy không?

## 21. Bài tập vận dụng

### Đề bài

Một chương trình ERP dự định:

- **W0:** FND.
- **W1:** FIN-A, INV-A, P2P-A.
- **W2:** MFG-A, FIN-B.
- **W3:** P2P-B.

Phụ thuộc: FND trước các unit; FIN-A và INV-A trước P2P-A; FIN-A, INV-A, P2P-A trước MFG-A; FIN-B trước P2P-B.

Sau W1, Alpha core đã ổn định và được xác nhận. Dữ liệu mới như sau:

| Unit | Điểm readiness mới | Điều kiện khác |
|---|---:|---|
| **MFG-A** | **4,20/5** | BOM/routing và WIP đã đối soát, SIT/UAT đạt |
| **FIN-B** | **3,10/5** | Công nợ ngoại tệ còn chênh, kế toán chưa sign-off |
| **P2P-B** | **4,30/5** | Vendor và PO mở đạt, nhưng phụ thuộc FIN-B |

Ngưỡng tham khảo là **4,0/5** để được xét làm ứng viên wave. Doanh nghiệp chỉ có **một đội migration đủ khả năng phụ trách một cutover tại một thời điểm**.

Hãy:

1. Xác định unit nào có thể xem xét cho wave tiếp theo, unit nào chưa được phép go-live và lý do.
2. Đề xuất thứ tự wave mới nếu FIN-B còn chậm, giải thích tại sao P2P-B không thể lên trước FIN-B dù điểm 4,30.
3. Đưa ra ba hành động khắc phục cho FIN-B liên quan công nợ ngoại tệ và đối soát.
4. Đề xuất hai kiểm thử SIT/UAT và một phép đối soát cho MFG-A.
5. Phân tích rủi ro của hai cutover đồng thời khi chỉ có một migration team.
6. Mô tả coexistence nếu Alpha đã chạy ERP mới còn Beta ở hệ cũ, bao gồm nguồn sự thật và tích hợp tạm.

### Gợi ý tự đối chiếu

- **MFG-A** là ứng viên hợp lý nếu toàn bộ gate riêng tiếp tục đạt và Alpha core đã ổn định. Điểm 4,20 **không tự là quyết định go-live**.
- **FIN-B** chưa đạt ngưỡng và còn dữ liệu công nợ không khớp; **P2P-B** bị hard dependency FIN-B dù điểm đã 4,30.
- Một cách sắp xếp hợp lệ là mở wave riêng **MFG-A**, tiếp tục làm sạch FIN-B, sau đó triển khai FIN-B khi đạt và chỉ sau đó mới xét P2P-B.
- FIN-B cần đối soát chứng từ theo pháp nhân, nguyên tệ, tỷ giá/ngày chốt và số quy đổi, sửa mapping hoặc dữ liệu theo phê duyệt, rehearsal và lấy sign-off.
- MFG-A cần thử xuất vật tư đúng lô, xác nhận WIP, hàng đạt/hàng loại, MES gửi trùng và đối soát nhập thành phẩm/giá thành.
- Hai cutover đồng thời tranh chấp người trực, công cụ và thời gian đối soát, làm tăng nguy cơ lỗi hoặc kéo dài cửa sổ ngừng hệ thống.
- Khi Beta còn ở hệ cũ, giữ ma trận system of record, đồng bộ master có chủ, kiểm soát quyền, báo cáo hợp nhất, giao diện tạm và lịch xử lý sự cố.

## 22. Ghi nhớ

Chia wave ERP là bài toán tổng hợp **đồ thị phụ thuộc nghiệp vụ + sẵn sàng dữ liệu + năng lực kiểm thử, vận hành và kiểm soát**, không chỉ là bảng ngày triển khai. **Hard dependency** và **cổng dữ liệu/kiểm soát** không thể được bù bằng điểm readiness trung bình. Wave chỉ thực sự sẵn sàng khi có thể vận hành giao dịch đầu–cuối, đối soát dữ liệu, quản lý quyền, xử lý lỗi tích hợp và chuyển đổi trong cửa sổ được duyệt.

Lộ trình bền vững là **vẽ phụ thuộc trước, đo readiness có bằng chứng, chia phạm vi wave phù hợp, chuẩn bị coexistence và cutover, xác nhận gate rồi mới cam kết go-live**. Khi một unit chưa đủ điều kiện, cần điều chỉnh thứ tự có phân tích tác động và phê duyệt đúng thẩm quyền, thay vì che blocker để giữ một mốc lịch không còn khả thi.
