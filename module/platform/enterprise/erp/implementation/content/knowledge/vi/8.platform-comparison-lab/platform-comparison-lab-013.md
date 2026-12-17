# Đánh giá một yêu cầu truy lô ở doanh nghiệp thương mại, nhà máy và công ty dịch vụ

## 1. Bối cảnh và mục tiêu của lab

**Truy lô (lot/batch traceability)** là khả năng xác định một lô vật tư, hàng hóa hoặc sản phẩm đã đi qua những sự kiện nào, hiện còn ở đâu và đã ảnh hưởng tới đối tượng nào. Trong ERP, câu hỏi “Lô này đã được sử dụng ở đâu?” có ba lời giải khác nhau:

- **Doanh nghiệp thương mại:** hàng từ lô nhà cung cấp đã nhập vào kho nào, được tách/chuyển kho ra sao, đã giao cho khách nào và còn bao nhiêu hàng có thể cách ly?
- **Nhà máy sản xuất:** nguyên vật liệu thuộc lô nào đã đi vào lệnh sản xuất nào, tạo ra lô thành phẩm nào, thành phẩm đã giao cho ai và còn tồn ở đâu?
- **Công ty dịch vụ có sử dụng vật tư:** vật tư thuộc lô nào đã được xuất dùng trong lệnh dịch vụ nào, tại địa điểm/thiết bị của khách hàng nào và cần kiểm tra lại những công việc nào?

Đó là ba kiểu **liên kết nghiệp vụ khác nhau**. Một màn hình “xem tồn kho theo lô” có thể đáp ứng câu hỏi đầu tiên ở mức cơ bản nhưng không tự chứng minh được khả năng nối lô nguyên liệu sang thành phẩm hoặc nối lô vật tư với thiết bị đã bảo dưỡng.

Lab thuộc chương **Lab và đối chứng** của dịch vụ **ERP_IMPLEMENTATION**. Nó sử dụng tư duy lựa chọn giải pháp, khảo sát fit-gap, thiết kế tích hợp, phân quyền, chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu và hỗ trợ sau go-live để **đánh giá một yêu cầu nghiệp vụ trên ba mô hình tổ chức**. Các tình huống, mã chứng từ, số lượng và ngưỡng thời gian đều là **dữ liệu giả định phục vụ học tập**, không phải yêu cầu pháp lý hay benchmark chung.

### Sau bài này, người học có thể

1. Viết một yêu cầu truy lô theo kết quả cần đạt và bộ dữ liệu kiểm chứng, không phụ thuộc tên nhà cung cấp ERP.
2. Phân biệt truy ngược nguồn gốc (*backward trace*) và truy xuôi tác động (*forward trace*) cho thương mại, sản xuất và dịch vụ.
3. Vẽ đúng đường liên kết giữa lô nhập, vận động kho, đơn giao hàng, tiêu hao sản xuất, lô thành phẩm, phiếu dịch vụ và thiết bị khách hàng.
4. Xây bộ kịch bản UAT có kết quả kỳ vọng, bao gồm ngoại lệ, bảo mật, đối soát và không báo sai đối tượng bị ảnh hưởng.
5. So sánh chức năng sẵn có, cấu hình, tích hợp và tùy chỉnh theo cùng bộ tiêu chí và yêu cầu bằng chứng từ demo.
6. Phân trách nhiệm khách hàng, nhà cung cấp, bên tích hợp và chủ dữ liệu để vận hành truy lô được sau chuyển đổi.

## 2. Chuẩn hóa khái niệm trước khi so sánh

| Khái niệm | Ý nghĩa | Điều cần kiểm chứng trên ERP |
|---|---|---|
| SKU/mã vật tư | Định danh loại hàng | Cùng mã có thể tồn tại nhiều lô; không truy theo SKU đơn thuần. |
| Lô nhà cung cấp | Mã lô do nhà sản xuất/nhà cung cấp công bố | Phải lưu được cùng nhà cung cấp, vật tư và chứng từ nhận; mã có thể trùng giữa các nhà cung cấp. |
| Lô nội bộ | Định danh ERP dùng để quản lý lượng nhập/xử lý | Phải ánh xạ được về lô nguồn; một lô nguồn có thể nhập nhiều lần hoặc tách thành nhiều lô nội bộ. |
| Serial | Mã duy nhất của từng đơn vị/thiết bị nếu có | Không thay thế bằng lô khi nghiệp vụ đòi hỏi truy riêng từng thiết bị. |
| Genealogy | Quan hệ nguồn vào → quá trình → đầu ra | Đặc biệt quan trọng khi sản xuất dùng nhiều lô nguyên liệu để tạo nhiều lô thành phẩm. |
| Backward trace | Từ hàng giao, thành phẩm, vật tư đã lắp hoặc thiết bị lần về lô nguồn | Trả về đúng lô và chứng từ phát sinh. |
| Forward trace | Từ lô nghi vấn tìm toàn bộ các lần xuất dùng, đầu ra và đối tượng chịu ảnh hưởng | Không bỏ sót và không báo nhầm lô khác. |
| Quarantine/hold | Tạm khóa không cho xuất dùng khi có cảnh báo chất lượng | Có quyền duyệt, lý do, thời điểm, phạm vi áp dụng và nhật ký. |
| Recall/field action | Quy trình thu hồi hoặc kiểm tra lại đối tượng đã giao/sử dụng | Xác định chủ sở hữu và bằng chứng đã thông báo/xử lý. |
| Event ledger | Nhật ký các sự kiện nhận, chuyển, tiêu hao, xuất, trả, hủy, điều chỉnh | Có khóa duy nhất, dấu thời gian, nguồn, số lượng, trạng thái, tài liệu tham chiếu. |

**Truy lô khác với FIFO hoặc FEFO.** FIFO và FEFO là quy tắc gợi ý chọn lượng xuất (theo thứ tự nhập hoặc hạn dùng); truy lô yêu cầu biết **thực tế đã xuất từ lô nào**, có thể khác phương án gợi ý khi có ngoại lệ được phép. Cũng không nên đồng nhất “đã nhập hệ thống” với “đã được phép sử dụng”: lô đang giữ chất lượng có thể vẫn thuộc tồn kho nhưng không khả dụng.

Để không nhầm hai mã giống nhau, khóa truy vết có thể cần tổ hợp **pháp nhân + mã hàng + nguồn/nhà cung cấp + lô nội bộ + lô nhà cung cấp**. Cách đặt khóa phụ thuộc kiến trúc, nhưng quan hệ và tính duy nhất phải được kiểm chứng. Ghi đầy đủ đơn vị tính, ngày/giờ với múi giờ và trạng thái chứng từ để tránh diễn giải sai trong các đợt chuyển đổi.

## 3. Đề bài chung và giả định của ba ca độc lập

**Cảnh báo giả định:** nhà cung cấp thông báo vật tư **MAT-SEAL-01 (keo làm kín dạng ống)** thuộc **lô nguồn SUP-L2606-A** cần được cách ly và rà soát vì có khả năng không đạt chất lượng. Doanh nghiệp phải xác định đầy đủ lượng còn giữ và mọi khách hàng/sản phẩm/công việc đã dùng đúng lô này, sau đó tạo hồ sơ xử lý.

Ba doanh nghiệp A, B và C được mô phỏng **độc lập**. Mã vật tư và mã lô nguồn giống nhau chỉ để đối chiếu sự khác biệt quy trình. **Không cộng số lượng của các ca để tạo tồn của một doanh nghiệp**, không coi chứng từ của A có liên quan đến chứng từ B hoặc C.

### Yêu cầu nghiệp vụ chung: TRC-01

> Khi nhận cảnh báo về một lô nguồn, người được phân quyền phải truy xuôi toàn bộ điểm lưu giữ và đối tượng đã nhận hoặc sử dụng, truy ngược từ từng chứng từ đầu ra về lô nguồn, phát hành danh sách cần xử lý có thể đối chiếu đến chứng từ, và lưu đầy đủ quyết định cách ly/thu hồi/kiểm tra lại.

**Tiêu chí chấp nhận cho lab:**

- Trả đúng **100% các đối tượng bị ảnh hưởng trong bộ dữ liệu thử**, đồng thời không đưa lô không liên quan vào kết quả. Đây là mức kiểm thử cho bộ dữ liệu cố định, không mặc nhiên cam kết 100% trong mọi dữ liệu sản xuất.
- Hoàn tất thao tác tìm danh sách sơ bộ trong **30 phút** kể từ khi nhân viên được cấp quyền bắt đầu tác vụ thử. Đây là mục tiêu giả định của lab; dự án thật phải thống nhất SLA theo quy mô, lượng giao dịch và rủi ro.
- Có thể truy từ kết quả về **mã chứng từ, thời điểm, số lượng, đơn vị tính, tổ chức/kho, lô nguồn, người thực hiện và trạng thái**.
- Hàng còn ở kho được khóa theo đúng phạm vi; các đối tượng đã xuất được chuyển tới quy trình xử lý, **không âm thầm hủy chứng từ lịch sử**.
- Kết quả truy vấn và các quyết định được lưu nhật ký để phục vụ kiểm tra; người không có quyền không thể thay đổi trạng thái cách ly hoặc xem dữ liệu khách hàng ngoài phạm vi.

Điều kiện truy lô là một yêu cầu có **hai chiều**: tìm đối tượng chịu ảnh hưởng từ lô gốc và lần ngược từ một đối tượng cụ thể để chứng minh tại sao nó thuộc danh sách. Không nên đánh giá đạt khi một trong hai chiều không làm được.

## 4. Ca A — Doanh nghiệp thương mại: lô nhập → kho → giao hàng

**Mô hình:** Công ty A mua và bán lại hàng đóng ống, không biến đổi vật tư thành sản phẩm khác. Mỗi lần giao hàng ghi được lô thực xuất; hai kho A1 và A2 thuộc cùng công ty. Giả định mọi chứng từ dưới đây đã được post hợp lệ, không có giao dịch khác liên quan tới lô này.

| Sự kiện | Chứng từ | Vật tư/lô | Số lượng (ống) | Kết quả |
|---|---|---|---:|---|
| Nhận từ nhà cung cấp | GR-A01 | MAT-SEAL-01 / SUP-L2606-A | +100 tại A1 | ERP ghi lô nội bộ LA-01, tham chiếu lô nguồn. |
| Chuyển nội bộ | TR-A01 | LA-01 | 30 từ A1 → A2 | Kho A2 nhận đủ, giữ liên kết lô. |
| Giao khách hàng | SH-A01 | LA-01 | 40 từ A1 tới khách CUS-A01 | Ghi chính xác lô trên dòng giao hàng. |
| Giao khách hàng | SH-A02 | LA-01 | 35 từ A1/A2 theo chứng từ đã xác nhận | Ghi khách CUS-A02 và nguồn xuất cụ thể. |
| Tồn còn lại | STOCK-A | LA-01 | 25 toàn công ty | Được phân bổ theo kho và đủ điều kiện khóa. |

**Lưu ý tính nhất quán:** sau chuyển A1 còn 70, A2 có 30. Để giao 35 chiếc ở SH-A02, giả định **25 từ A1 và 10 từ A2**; khi đó SH-A01 lấy 40 từ A1, tồn cuối **A1 = 5 và A2 = 20**, tổng **25**. Một phiếu giao nhiều kho cần ghi được **dòng xuất theo kho và lô**, không chỉ số tổng 35.

### Kết quả truy xuôi phải tìm được

1. **Hàng tồn cần cách ly:** 5 ống ở A1 và 20 ống ở A2; tổng 25.
2. **Khách hàng cần xem xét thông báo:** CUS-A01 nhận 40 ống qua SH-A01; CUS-A02 nhận 35 ống qua SH-A02.
3. **Tổng lượng thuộc lô đã nhận:** 100 ống = **75 đã giao + 25 còn tồn**; không tự trừ một giao dịch chuyển nội bộ khỏi tổng lượng sở hữu.

Để truy ngược, chọn dòng SH-A02 từ A2, đi về giao dịch xuất của A2 → lô nội bộ LA-01 → lần chuyển TR-A01 → lần nhận GR-A01 → lô nhà cung cấp SUP-L2606-A. Nếu ERP chỉ hiển thị “SKU MAT-SEAL-01 đã bán 75” mà không chứng minh những dòng bán thực sự dùng **LA-01**, yêu cầu chưa đạt.

**Điểm khó của thương mại:** nhập cùng một lô qua nhiều đợt, tách kiện, đổi bin, chuyển giữa kho, giao một phần, trả hàng, thay bao bì và bán nhiều đơn vị tính. Điều quan trọng là bảo toàn tham chiếu lô thực xuất qua từng bước.

## 5. Ca B — Nhà máy: lô nguyên vật liệu → lệnh sản xuất → lô thành phẩm

**Mô hình:** Nhà máy B dùng MAT-SEAL-01 làm một vật tư trong quá trình sản xuất thiết bị có mã **FG-B01**. Một đơn vị thành phẩm không tương đương một ống keo; **không cộng số ống nguyên liệu với số chiếc thành phẩm**. Giả định các lượng tiêu hao, sản lượng và giao hàng đã được xác nhận.

| Sự kiện | Chứng từ | Lô liên quan | Lượng | Ý nghĩa |
|---|---|---|---:|---|
| Nhập nguyên vật liệu | GR-B01 | SUP-L2606-A → LB-01 | 80 ống | Nhận vào kho nguyên liệu. |
| Cấp vật tư cho sản xuất | GI-B11 | LB-01 → MO-B11 | 25 ống | Vật tư tiêu hao thực tế cho MO-B11. |
| Ghi nhận thành phẩm | GR-FG-B11 | MO-B11 → FGLOT-B11 | 50 chiếc FG-B01 | Lô thành phẩm có quan hệ với vật tư LB-01. |
| Cấp vật tư cho sản xuất | GI-B12 | LB-01 → MO-B12 | 15 ống | Vật tư tiêu hao thực tế cho MO-B12. |
| Ghi nhận thành phẩm | GR-FG-B12 | MO-B12 → FGLOT-B12 | 30 chiếc FG-B01 | Lô thành phẩm thứ hai có cùng nguồn vật tư. |
| Giao thành phẩm | SH-B11 | FGLOT-B11 | 30 chiếc tới CUS-B01 | 20 chiếc FGLOT-B11 còn ở kho. |
| Giao thành phẩm | SH-B12 | FGLOT-B12 | 10 chiếc tới CUS-B02 | 20 chiếc FGLOT-B12 còn ở kho. |

### Kết quả bắt buộc

- **Nguyên vật liệu nghi vấn còn tồn:** 80 − 25 − 15 = **40 ống LB-01**; phải xem xét khóa lượng này.
- **Lệnh sản xuất đã tiêu hao lô:** MO-B11 và MO-B12.
- **Lô thành phẩm có quan hệ với lô nguyên liệu:** FGLOT-B11 (**50 chiếc**) và FGLOT-B12 (**30 chiếc**), tổng **80 chiếc FG-B01 bị ảnh hưởng tiềm tàng**.
- **Thành phẩm đã giao cần đánh giá/thu hồi:** CUS-B01 nhận 30 chiếc FGLOT-B11; CUS-B02 nhận 10 chiếc FGLOT-B12.
- **Thành phẩm còn tồn cần cách ly:** 20 chiếc FGLOT-B11 và 20 chiếc FGLOT-B12, tổng 40 chiếc.

Tổng 80 chiếc thành phẩm được tạo ra là **sản lượng đầu ra**, không phải “80 ống đã dùng”; nguyên vật liệu đã dùng là 40 ống. Phép đối soát riêng cho nguyên liệu là **80 nhận − 40 tiêu hao = 40 còn**; phép đối soát riêng cho thành phẩm là **80 tạo − 40 giao = 40 còn**.

### Quan hệ genealogy cần có

Truy xuôi phải đi được:

**GR-B01 → LB-01 → GI-B11/MO-B11 → FGLOT-B11 → SH-B11/CUS-B01**, đồng thời theo nhánh **MO-B12 → FGLOT-B12 → SH-B12/CUS-B02**.

Truy ngược từ một thiết bị có serial (nếu doanh nghiệp theo dõi serial) phải lần về lô thành phẩm, lệnh sản xuất, danh sách **lô nguyên vật liệu thực tế đã tiêu hao** và chứng từ nhận. Chỉ lưu BOM định mức chưa đủ: BOM cho biết vật tư **dự kiến**; genealogy phải phản ánh việc cấp phát hoặc tiêu hao **thực tế**, kể cả thay lô giữa ca sản xuất.

**Điểm khó của nhà máy:** một lệnh có thể dùng nhiều lô đầu vào; một lô đầu vào có thể đi vào nhiều lệnh; bán thành phẩm có thể qua nhiều công đoạn; sản phẩm có thể được gia công lại, tháo lắp hoặc phối trộn. Vì vậy, nhiều trường hợp cần lưu **đồ thị quan hệ nhiều-nhiều** và phạm vi ảnh hưởng theo lô thành phẩm/serial, không chỉ một trường văn bản “lô nguyên liệu” trên phiếu nhập thành phẩm.

## 6. Ca C — Công ty dịch vụ: lô vật tư → công việc → thiết bị/địa điểm

**Mô hình:** Công ty C cung cấp bảo dưỡng thiết bị tại cơ sở khách hàng. Nhân viên mang keo làm kín theo lô đến công trường và ghi **lượng thực dùng** vào phiếu công việc. Mỗi phiếu dưới đây liên kết một khách hàng, địa điểm và thiết bị cụ thể. Vật tư tiêu hao sau khi lắp đặt không còn nằm trong kho, nhưng vẫn có thể gây rủi ro cần kiểm tra lại.

| Sự kiện | Chứng từ | Lô và lượng | Đối tượng |
|---|---|---|---|
| Nhập vật tư | GR-C01 | LC-01 từ SUP-L2606-A: 60 ống | Kho vật tư dịch vụ |
| Xuất dùng thực tế | USE-C11 / WO-C11 | LC-01: 10 ống | Khách CUS-C01, địa điểm SITE-C01, thiết bị ASSET-C01 |
| Xuất dùng thực tế | USE-C12 / WO-C12 | LC-01: 8 ống | Khách CUS-C02, địa điểm SITE-C02, thiết bị ASSET-C02 |
| Xuất dùng thực tế | USE-C13 / WO-C13 | LC-01: 6 ống | Khách CUS-C03, địa điểm SITE-C03, thiết bị ASSET-C03 |
| Tồn tại kho | STOCK-C | LC-01: 36 ống | Chưa xuất dùng trong công việc |

### Kết quả bắt buộc

1. **Vật tư còn tồn cần giữ:** 60 − 10 − 8 − 6 = **36 ống**.
2. **Phiếu dịch vụ có liên quan:** WO-C11, WO-C12, WO-C13, kèm vật tư đã tiêu hao lần lượt **10, 8, 6 ống**.
3. **Đối tượng cần đánh giá kiểm tra lại:** ba thiết bị ASSET-C01, ASSET-C02, ASSET-C03 tại ba địa điểm và khách hàng tương ứng.
4. **Tổng lượng đã dùng:** 24 ống; mọi đơn vị tiêu hao phải có tham chiếu về lô LC-01 và lần nhập GR-C01.

Để truy ngược từ ASSET-C02: chọn hồ sơ thiết bị → lịch sử WO-C12 → phiếu thực dùng USE-C12 → lô LC-01 → GR-C01 → lô nhà cung cấp SUP-L2606-A. Nếu chỉ có hóa đơn dịch vụ với dòng “phí bảo dưỡng”, ERP **chưa chứng minh** được đã dùng lô vật tư nào.

**Điểm khó của dịch vụ:** lệnh công việc có thể kéo dài nhiều ngày, một nhân viên có thể dùng vật tư từ xe dịch vụ, một thiết bị có nhiều lần bảo dưỡng và khách hàng có thể đổi chủ/địa điểm. Cần ghi đúng **thời điểm thực dùng, thiết bị, địa điểm, người thực hiện, số lượng và lô**. Trả vật tư chưa dùng phải hoàn tồn có tham chiếu; thay thế linh kiện nên liên kết serial của linh kiện mới nếu cần.

**Phạm vi áp dụng:** nếu công ty cung cấp **dịch vụ thuần túy không dùng vật tư theo lô**, không nên giả tạo một lô hàng cho mọi giờ tư vấn. Lúc đó bài toán tương ứng là truy nguồn phiên bản tài liệu, cấu hình, bộ dữ liệu, người thực hiện hoặc thay đổi đã đưa vào dịch vụ. Yêu cầu truy lô vật lý chỉ phù hợp khi thật sự có vật tư/hàng hóa/thiết bị gắn với giao dịch dịch vụ.

## 7. So sánh ba mô hình với cùng câu hỏi truy lô

| Chiều đánh giá | Thương mại A | Nhà máy B | Dịch vụ C |
|---|---|---|---|
| Đối tượng ban đầu | Lô hàng mua để bán lại | Lô nguyên vật liệu | Lô vật tư dùng khi thực hiện dịch vụ |
| Liên kết quan trọng nhất | Receipt → tồn theo kho → dòng giao hàng → khách | Receipt → tiêu hao thực tế → lệnh sản xuất → lô thành phẩm → khách | Receipt → xuất dùng thực tế → phiếu dịch vụ → thiết bị/địa điểm/khách |
| Đối tượng bị ảnh hưởng khi truy xuôi | Khách nhận hàng và tồn lô còn lại | Thành phẩm/lô/serial, khách đã nhận và tồn nguyên vật liệu + thành phẩm | Phiếu công việc, thiết bị và địa điểm khách; tồn vật tư chưa dùng |
| Mối quan hệ khó | Chuyển kho, tách kiện, trả hàng, nhiều dòng giao | Nhiều lô đầu vào, nhiều đầu ra, rework, bán thành phẩm | Vật tư trên xe, tiêu hao ở hiện trường, nhiều thiết bị/công việc |
| Dữ liệu phải có | Dòng shipment có lot và location | Material issue/consumption và production genealogy | Actual material usage gắn WO + asset/site |
| Hệ thống thường liên quan | ERP, WMS, OMS, vận chuyển | ERP, MES, WMS, chất lượng | ERP, FSM/CMMS, ứng dụng kỹ thuật viên, kho xe |
| Quyền cách ly/ngăn xuất | Kho/QA theo thẩm quyền | QA + kho + sản xuất theo quy trình | Kho dịch vụ + điều phối nhân viên hiện trường |
| Biện pháp sau cảnh báo | Hold stock, xác định đơn và khách đã nhận | Hold raw/FG, đánh giá lô thành phẩm, thu hồi nếu cần | Hold stock, rà soát phiếu dịch vụ và lên lịch kiểm tra lại thiết bị |

**Đối chứng cốt lõi:** một ERP có chức năng “lot tracking” ở phân hệ kho mới chứng minh được một phần yêu cầu. Với nhà máy phải chứng minh tiếp phần **genealogy sản xuất**; với dịch vụ phải chứng minh **material usage liên kết work order và asset/site**. Nếu không có dữ liệu nối này, có thể cần cấu hình, kết nối MES/FSM hoặc bổ sung tính năng; phải đánh giá tác động đến chi phí và khả năng duy trì.

## 8. Mô hình dữ liệu và cách truy vết hai chiều

Một thiết kế truy lô có thể hình dung là các **nút** (lô, kho, chứng từ, lệnh, thành phẩm, khách hàng, thiết bị) và các **cạnh có chứng cứ** (nhận, chuyển, tiêu hao, tạo thành phẩm, giao, lắp đặt). Mỗi quan hệ phải mang mã chứng từ, trạng thái, ngày/giờ, số lượng và nguồn dữ liệu.

```mermaid
flowchart LR
    S[Lô nhà cung cấp] --> R[Nhận hàng + lô nội bộ]
    R --> D[Kho và vận động tồn]
    D --> SA[Dòng giao hàng thương mại]
    SA --> CA[Khách nhận hàng]
    D --> MI[Tiêu hao nguyên vật liệu]
    MI --> MO[Lệnh/công đoạn sản xuất]
    MO --> FG[Lô hoặc serial thành phẩm]
    FG --> SB[Giao thành phẩm]
    SB --> CB[Khách mua thành phẩm]
    D --> U[Xuất dùng vật tư]
    U --> WO[Phiếu dịch vụ]
    WO --> AS[Thiết bị và địa điểm khách]
```

Sơ đồ thể hiện **ba nhánh nghiệp vụ thay thế**; không có nghĩa mỗi lô của một công ty đồng thời phải đi qua cả ba nhánh. Luồng **truy xuôi** đi từ trái qua phải; **truy ngược** dùng liên kết theo chiều ngược lại từ một đối tượng đã nhận hoặc sử dụng.

### Các trường dữ liệu tối thiểu

| Thực thể | Trường bắt buộc hoặc nên có | Mục đích |
|---|---|---|
| Lô | InternalLotID, SupplierLot, SKU, SupplierID, ngày nhận, hạn dùng nếu có, trạng thái QA | Tìm đúng lô; tránh trùng do chỉ dùng SupplierLot. |
| Giao dịch kho | MovementID, LotID, warehouse/bin, movement type, quantity, UOM, timestamp, reference, posting status | Tái lập đường đi và tồn tại thời điểm cảnh báo. |
| Dòng giao khách | DeliveryLineID, SKU, LotID, quantity, customer, ship date, warehouse | Xác định khách và lượng đã nhận theo lô. |
| Tiêu hao sản xuất | MaterialIssueID, LotID, work order, actual quantity, time | Nối lô nguyên vật liệu với lệnh đã dùng thực. |
| Lô đầu ra sản xuất | ProductionReceiptID, work order, FinishedLotID, SKU, actual quantity | Nối đầu ra với các lô đầu vào. |
| Phiếu dịch vụ | WorkOrderID, customer, site, asset, service date/status | Xác định đối tượng dịch vụ cần theo dõi. |
| Vật tư dùng trong dịch vụ | UsageID, WorkOrderID, LotID, quantity, technician, time | Chứng minh lô nào đã lắp hoặc sử dụng thực tế. |
| Audit và xử lý | TraceRunID, query scope/time, người chạy, kết quả, hold/notification/closure status | Lưu bằng chứng hành động sau truy vết. |

**Nguyên tắc truy vết:** không nối chứng từ chỉ vì chúng dùng cùng SKU hoặc cùng ngày. Liên kết cần **khóa nghiệp vụ đã xác thực**; ví dụ một production order có thể sử dụng nhiều lô cùng SKU, nên không thể tự suy “lô cũ nhất” khi chưa có record tiêu hao thực tế.

### Thuật toán khái niệm

```text
trace_forward(supplier_lot, sku, supplier, legal_entity, as_of_time):
    roots = tìm các lô nội bộ liên kết đúng lô nguồn trong phạm vi
    visited = tập rỗng
    queue = roots
    results = tập rỗng

    while queue còn phần tử:
        node = lấy khỏi queue
        if node đã có trong visited: tiếp tục
        thêm node vào visited

        for edge in quan hệ nghiệp vụ hợp lệ, đã post, đúng phạm vi/thời điểm:
            if edge liên kết từ node:
                lưu dấu vết chứng từ của edge
                thêm edge.destination vào queue
                nếu là shipment/work order/finished lot/stock:
                    thêm đối tượng bị ảnh hưởng cùng bằng chứng vào results

    trả về results đã khử trùng đối tượng nhưng giữ đủ các chứng từ gốc
```

Đây là **giả mã mô tả logic**, không phải API hay SQL có thể chạy ngay. Đồ thị có thể chứa vòng do trả hàng, chuyển qua lại hoặc sửa chứng từ; cần tập `visited` để tránh lặp vô hạn nhưng vẫn bảo toàn các **đường quan hệ khác nhau** dẫn tới cùng đối tượng. Khử trùng **khách hàng** để gửi thông báo không có nghĩa được bỏ các dòng giao hàng/thiết bị liên quan; một khách có thể nhận nhiều lô hoặc nhiều lần.

Với chuyển đổi đơn vị tính, phải quy đổi về đơn vị cơ sở theo quy tắc có phiên bản, không cộng ống với hộp hoặc chiếc thành phẩm. Dữ liệu hủy/đảo cần lưu để truy vết lịch sử và tính lại số lượng hợp lệ; không tự xóa giao dịch đã bị reversal khỏi dấu vết kiểm toán.

## 9. Thiết kế buổi demo đối chứng và khảo sát fit-gap

Một buổi demo ERP có giá trị khi nhà cung cấp **chạy cùng bộ dữ liệu, cùng câu hỏi và cùng kỳ vọng** ở ba mô hình. Tránh chấp nhận slide mô tả “hỗ trợ truy lô” mà không có chứng từ phát sinh và thao tác truy ngược.

### Kịch bản demo bắt buộc

1. **Khởi tạo và khóa dữ liệu:** nhập đúng các chứng từ GR, TR, SH, GI, MO, FG và USE của mỗi ca; xác nhận các số lượng độc lập.
2. **Nhập cảnh báo:** người có quyền chỉ định SUP-L2606-A và vật tư tương ứng; ghi lý do, thời điểm, trạng thái và phạm vi pháp nhân.
3. **Truy xuôi:** từ lô nguồn tạo danh sách tồn còn lại, các lần giao hoặc sử dụng, các lô đầu ra và đối tượng liên quan.
4. **Truy ngược:** chọn ít nhất một khách đã giao, một lô thành phẩm và một thiết bị của ba ca để truy tới lô nguồn; xuất bằng chứng liên kết.
5. **Tác nghiệp sau tìm thấy:** hold đúng stock/lot, tạo tác vụ hoặc danh sách thông báo/kiểm tra lại; ghi người duyệt và trạng thái xử lý.
6. **Thử ngoại lệ:** lô khác cùng SKU, chuyển kho nhiều bước, một giao dịch bị gửi lặp và một chứng từ bị đảo; chứng minh không gây báo nhầm, đếm trùng hoặc làm biến mất lịch sử.
7. **Bàn giao và tái chạy:** cho người dùng của K tự thao tác trên môi trường thử, xuất log, chứng từ và báo cáo; ghi công việc phải cấu hình/tích hợp/tùy chỉnh thêm.

### Phân loại fit-gap

| Kết luận demo | Điều kiện ghi nhận | Ảnh hưởng dự án |
|---|---|---|
| **Đáp ứng chuẩn** | Chức năng có trong phiên bản và license đang xét, thao tác được trên dữ liệu thử | Kiểm thử và đào tạo; không tự phát sinh phí tùy chỉnh. |
| **Đáp ứng bằng cấu hình** | Có thể cấu hình luồng, quyền, trường và báo cáo không cần phát triển đặc thù | Phải dự toán công cấu hình, test và quản trị thay đổi. |
| **Đáp ứng qua tích hợp** | Dữ liệu liên kết nằm ở WMS/MES/FSM hoặc hệ thống khác | Dự toán giao diện, mapping, API, retry, đối soát và support. |
| **Đáp ứng bằng phát triển bổ sung** | Phải viết chức năng, báo cáo hoặc luật truy lô mới | Kiểm tra kỹ rủi ro nâng cấp, hiệu năng, bảo trì, tài liệu và quyền sở hữu mã. |
| **Chưa đáp ứng/không chứng minh được** | Demo không trả đúng kết quả hoặc không có bằng chứng | Không chấm đạt theo lời hứa; có phương án thay thế hoặc loại ứng viên nếu là tiêu chí bắt buộc. |

Ví dụ, nếu nhà máy dùng MES để lưu lô tiêu hao nhưng ERP chỉ lưu lệnh sản xuất, một demo tổng hợp có thể đáp ứng yêu cầu qua **tích hợp ERP–MES**. Cần xem cả hai chiều đồng bộ, cơ chế sửa khi lệnh thay lô và cách query genealogy khi MES tạm mất kết nối; không chỉ kiểm tra tồn lô trong ERP.

## 10. Thang điểm so sánh giải pháp có điều kiện loại trừ

Một tiêu chí bắt buộc nên được đánh giá **đạt/không đạt trước khi cộng điểm**. Với lab, ba điều kiện tối thiểu theo ngành là:

- **Thương mại:** truy được dòng giao thực tế từ lô và truy ngược đơn đã giao về chứng từ nhận.
- **Sản xuất:** truy được **lô nguyên liệu thực tế tiêu hao → lệnh sản xuất → lô/serial thành phẩm**, kể cả quan hệ nhiều-nhiều nếu quy trình có.
- **Dịch vụ:** truy được **lô vật tư thực dùng → work order → thiết bị/địa điểm/khách**, đồng thời truy ngược từ thiết bị về phiếu dùng vật tư.

Nếu một điều kiện thiết yếu chưa có phương án đáp ứng khả thi và được chấp thuận trong SOW, ứng viên **không đạt yêu cầu cho mô hình đó**, dù điểm tổng các tiêu chí khác cao.

### Mẫu rubric sau khi qua điều kiện bắt buộc

Chấm mỗi tiêu chí từ **0 đến 3**: 0 = không chứng minh; 1 = chỉ làm với thao tác thủ công/rủi ro cao; 2 = làm được với cấu hình/tích hợp và kiểm soát xác nhận; 3 = thao tác đáp ứng trọn kịch bản và có bằng chứng vận hành rõ. Điểm chuẩn hóa = `điểm / 3 × trọng số`.

| Tiêu chí | Trọng số | Bằng chứng cần xem |
|---|---:|---|
| Độ đầy đủ liên kết theo mô hình nghiệp vụ | 30 | Kết quả đúng mọi nhánh trong dữ liệu thử, cả forward/backward. |
| Độ chính xác và xử lý ngoại lệ | 20 | Không báo lô khác; xử lý reversal, rework, giao lặp, trả hàng. |
| Chất lượng dữ liệu và audit trail | 15 | Khóa nguồn, log, dấu thời gian, trạng thái, xuất bộ bằng chứng. |
| Vận hành cách ly/thu hồi hoặc kiểm tra lại | 15 | Phân quyền, hold, tác vụ, người duyệt, báo cáo đóng. |
| Tích hợp và khả năng bảo trì | 10 | API/MES/WMS/FSM, retry, đối soát, upgrade và trách nhiệm support. |
| Chi phí sở hữu và triển khai | 10 | License, cấu hình, phát triển, giao diện, dữ liệu, hypercare, phí định kỳ. |
| **Tổng** | **100** | Chỉ so khi cùng giả định về phạm vi và bộ dữ liệu. |

**Ví dụ tính điểm:** một giải pháp giả định đạt lần lượt **3, 2, 3, 2, 2, 1** điểm theo sáu dòng tiêu chí; kết quả là `30 + 13,33 + 15 + 10 + 6,67 + 3,33 = 78,33/100` (làm tròn). Nếu giải pháp đó không hỗ trợ genealogy thực tế cho nhà máy và chưa có phương án tích hợp khả thi, nhà máy vẫn **không đạt điều kiện bắt buộc**, bất kể điểm số. Trọng số trên là **mẫu dùng trong lab**, có thể điều chỉnh theo rủi ro doanh nghiệp và phải chốt trước demo.

Khi đề xuất giải pháp, cần ghi rõ lựa chọn:

- **Dùng chuẩn:** phù hợp nhất khi quy trình thực tế chấp nhận được cơ chế quản lý lô sẵn có.
- **Cấu hình/quy trình:** phù hợp khi cần thêm phê duyệt, quyền, trạng thái giữ hàng hoặc cách chụp báo cáo.
- **Tích hợp:** phù hợp khi WMS, MES hoặc FSM đang sở hữu dữ liệu sự kiện thực tế; bắt buộc có đồng bộ/đối soát.
- **Tùy chỉnh:** chỉ chọn nếu lợi ích và rủi ro được đánh giá, đồng thời có cách test, nâng cấp và hỗ trợ dài hạn.
- **Chuyển quy trình hoặc chia giai đoạn:** cân nhắc khi không đủ dữ liệu lịch sử hoặc chưa sẵn sàng thiết bị ghi lô, nhưng không được dùng biện pháp tạm để bỏ qua yêu cầu an toàn trọng yếu đã xác định.

## 11. Bộ UAT truy lô theo ngành

### Bảng kịch bản bắt buộc

| ID | Phạm vi | Đầu vào/bước chính | Kết quả kỳ vọng |
|---|---|---|---|
| TRC-A01 | Thương mại | Từ SUP-L2606-A truy xuôi sau GR/TR/SH | CUS-A01 40, CUS-A02 35; tồn A1 5, A2 20. |
| TRC-A02 | Thương mại | Từ dòng SH-A02 xuất ở A2 truy ngược | Đi qua LA-01, TR-A01, GR-A01 về lô nguồn đúng. |
| TRC-A03 | Thương mại | Hold lô LA-01 tại cả hai kho | Khóa đúng 25 ống còn tồn; không khóa lô khác. |
| TRC-B01 | Nhà máy | Từ LB-01 truy genealogy | MO-B11 và MO-B12; FGLOT-B11 50, FGLOT-B12 30. |
| TRC-B02 | Nhà máy | Truy các thành phẩm còn tồn/đã giao | 20 + 20 còn tồn; 30 tới CUS-B01, 10 tới CUS-B02. |
| TRC-B03 | Nhà máy | Từ FGLOT-B12 truy ngược | FGLOT-B12 → MO-B12 → GI-B12 → LB-01 → GR-B01. |
| TRC-C01 | Dịch vụ | Từ LC-01 truy xuôi | WO-C11, WO-C12, WO-C13 và ASSET-C01/02/03; tồn 36. |
| TRC-C02 | Dịch vụ | Từ ASSET-C02 truy ngược | WO-C12 → USE-C12: 8 ống → LC-01 → GR-C01. |
| TRC-C03 | Dịch vụ | Hold tồn và tạo tác vụ hiện trường | Hold 36 ống; có 3 tác vụ rà soát thiết bị theo quyền. |
| TRC-X01 | Cả ba | Truy lô SUP-L2606-B cùng SKU (lô không liên quan) | Không xuất hiện trong kết quả của SUP-L2606-A. |
| TRC-X02 | Cả ba | Gửi lặp sự kiện nhập/xuất/dùng hoặc đã hủy | Không tạo hai giao dịch hợp lệ; vẫn có audit lịch sử. |
| TRC-X03 | Cả ba | Người không có quyền thay đổi hold/notification | Bị từ chối, có log và không thay kết quả nghiệp vụ. |
| TRC-X04 | Cả ba | Truy đúng tập kết quả và đo thời gian | Không thiếu/báo nhầm đối tượng; hoàn tất trong 30 phút theo giả định lab. |

**Ghi chú về TRC-X01:** lô SUP-L2606-B là **dữ liệu thử âm tính được thêm riêng** (có thể tạo chứng từ nhỏ cho từng ca để kiểm tra); không thuộc những lượng đã nêu trong ca A/B/C. Chỉ dùng nó kiểm tra lọc kết quả, không cộng lượng của nó vào phép đối soát lô SUP-L2606-A.

### Mẫu biên bản một test

| Trường | Ví dụ cho TRC-B01 |
|---|---|
| Mục tiêu | Từ nguyên liệu LB-01 xác định mọi lô thành phẩm dùng nguyên liệu này. |
| Dữ liệu | GR-B01 80 ống; GI-B11 25; GI-B12 15; FGLOT-B11 50; FGLOT-B12 30. |
| Người thao tác | Nhân viên QA nhà máy với vai trò đã được phê duyệt. |
| Expected | Hai lệnh MO-B11/MO-B12, hai lô FGLOT-B11/FGLOT-B12, lượng thực dùng 40 ống. |
| Actual | Ghi kết quả đọc trực tiếp từ môi trường thử, không điền “Pass” sẵn. |
| Evidence | Ảnh màn hình/bản xuất truy vết, log đối soát, mã chứng từ và dấu thời gian. |
| Verdict | Pass/Fail, defect ID, người kiểm tra và người phê duyệt nghiệp vụ. |

**Không gán trạng thái Pass khi chưa chạy thật.** Lab cung cấp kết quả kỳ vọng để kiểm thử; kết quả *actual* phải đến từ thao tác thực tế trên giải pháp được đánh giá.

## 12. Tích hợp, dữ liệu chuyển đổi và các rủi ro thường bị bỏ qua

### Tích hợp theo nguồn sự kiện

| Hệ thống | Sự kiện thường nằm ở đó | Điều cần gửi/đối chiếu với ERP |
|---|---|---|
| WMS | Nhận, chuyển bin, picking, xác nhận xuất theo lô | MovementID, SKU, lot, warehouse/bin, quantity, status, timestamp. |
| MES | Cấp phát vật tư, tiêu hao theo lệnh/công đoạn, ghi nhận thành phẩm | WorkOrderID, actual input lot, lượng, output lot/serial, công đoạn, chất lượng. |
| FSM/CMMS | Công việc hiện trường, thiết bị, vật tư thực sử dụng, xác nhận hoàn tất | WorkOrderID, customer/site/asset, material usage và lot, kỹ thuật viên, thời điểm. |
| CRM/OMS | Khách nhận hàng, đơn bán và trạng thái giao | Shipment line, khách, địa điểm, lượng/lô đã giao thực. |
| ERP tài chính | Định giá tồn, giá vốn, sổ phụ và chứng từ giao dịch | Đối soát số lượng và giá trị; không thay số lượng từ sự kiện trùng. |

Tích hợp phải hỗ trợ **idempotency** (cùng sự kiện gửi lại không tạo giao dịch nghiệp vụ trùng), retry có giới hạn, hàng đợi lỗi, correlation ID, cảnh báo và phát lại có kiểm soát. Gọi API thành công không chứng minh dữ liệu được ghi sổ: cần kiểm tra **mã chứng từ đích và trạng thái post**. Nếu MES/FSM chỉ gửi tổng số vật tư đã dùng mà không gửi lô, ERP không thể tự dựng genealogy đáng tin từ dữ liệu không tồn tại.

### Migration phải giữ liên kết lịch sử

Khi đổi ERP, không đủ để nạp “tồn 40 ống tại kho”. Cần quyết định có phải chuyển **lịch sử nhận, chuyển, xuất/giao, lô nguyên liệu đã dùng, lô thành phẩm, phiếu công việc và thiết bị** để tiếp tục truy lô hay không. Nếu chỉ chuyển tồn hiện tại, doanh nghiệp phải có **kho lưu lịch sử tra cứu được**, với khóa tham chiếu và quyền truy cập phù hợp, để xử lý cảnh báo về lô đã giao/dùng trước go-live.

Trong kế hoạch cutover, xác định giao dịch dở dang: hàng đang chuyển, nguyên liệu đã cấp nhưng chưa báo tiêu hao, thành phẩm chưa ghi nhận, phiếu dịch vụ đang mở và hàng nhân viên giữ trên xe. Đối soát cả **số lượng** lẫn **liên kết chứng từ**, có người nghiệp vụ ký chấp nhận. Nếu còn lỗ hổng dữ liệu, ghi rõ loại lô/kỳ/phạm vi không thể truy và phương án xử lý rủi ro; không tự đánh dấu hoàn tất.

### Rủi ro dữ liệu quan trọng

| Rủi ro | Dấu hiệu | Kiểm soát |
|---|---|---|
| Trùng mã lô nhà cung cấp | Hai nhà cung cấp đều dùng “L001” | Dùng khóa tổng hợp và ánh xạ lô nguồn–nội bộ. |
| Không ghi lot tại thời điểm dùng thực | Chỉ có SKU và số lượng | Bắt quét lot ở picking/consumption/work order; xử lý ngoại lệ có duyệt. |
| Dữ liệu cũ thiếu genealogy | Có thành phẩm nhưng mất phiếu cấp vật tư | Phục dựng có bằng chứng hoặc công bố giới hạn truy vết, đánh giá rủi ro. |
| Giao dịch lặp qua tích hợp | Nhập/xuất/tiêu hao bị đếm hai lần | Idempotency key, đối soát số sự kiện và chứng từ. |
| Rework, split, merge không có quan hệ | Mất liên kết đầu vào–đầu ra | Lưu quan hệ nhiều-nhiều theo công đoạn và lượng liên quan. |
| Truy vấn quá rộng theo SKU | Báo nhầm mọi khách mua cùng sản phẩm | Lọc bằng LotID và đường chứng từ thực tế. |
| Hold không lan đến điểm sử dụng | ERP khóa kho trung tâm nhưng xe dịch vụ vẫn xuất | Đồng bộ trạng thái và kiểm soát phân quyền ở kho xe/FSM. |
| Chia sẻ danh sách khách tràn lan | Lộ thông tin hợp đồng hoặc thiết bị | Giới hạn quyền xem, che dữ liệu và lưu audit. |

## 13. Trách nhiệm và hồ sơ nghiệm thu truy lô

| Vai trò | Trách nhiệm chính |
|---|---|
| **Chủ nghiệp vụ của K (QA/kho/sản xuất/dịch vụ)** | Xác định điều kiện truy lô và thu hồi/kiểm tra lại, phê duyệt quy trình, kết quả UAT, chấp nhận ngoại lệ. |
| **Chủ dữ liệu của K** | Chuẩn hóa SKU, lot, supplier, site, asset; phê duyệt mapping và đối soát trước/sau chuyển đổi. |
| **Nhà cung cấp ERP (N)** | Chứng minh chức năng chuẩn, giới hạn phiên bản/license, API, cơ chế audit/role, hỗ trợ lỗi sản phẩm theo hợp đồng. |
| **Bên triển khai/tích hợp (T)** | Khảo sát fit-gap, cấu hình, xây connector/report nếu có SOW, chuyển dữ liệu, điều phối SIT và chuẩn bị UAT. |
| **IT, bảo mật, vận hành của K** | Quản trị định danh/quyền, giám sát tích hợp, sao lưu và truy cập lịch sử, nhận runbook và xử lý ticket. |
| **PM/ban chỉ đạo** | Chốt phạm vi, điều kiện go-live, ngân sách, thay đổi và rủi ro còn tồn; theo dõi nghiệm thu. |

Một SOW cho truy lô phải định lượng tối thiểu: **pháp nhân/kho/địa điểm, số hệ thống liên quan, loại lô và serial, các loại sự kiện cần nối, số năm lịch sử, bộ UAT, yêu cầu báo cáo, thời gian tìm, quyền người dùng, quy tắc hold, SLA hỗ trợ và phạm vi lỗi/tùy chỉnh**. Tránh ghi đơn giản “có chức năng truy lô” vì không xác định được phạm vi nghiệp vụ.

Trong nghiệm thu cần bàn giao bản đồ dữ liệu và quan hệ, tài liệu cấu hình, bản quyền thành phần nếu có, kịch bản UAT có expected/actual, danh sách lỗi, bản xuất truy lô ba ca, log đối soát, nhật ký phân quyền, runbook xử lý cảnh báo và trách nhiệm vận hành sau hypercare.

## 14. Bài tập thực hành: tìm đối tượng bị ảnh hưởng và đánh giá giải pháp

Dùng ba ca giả định của bài, **không gộp tồn giữa A/B/C**. Cảnh báo chỉ liên quan **SUP-L2606-A**.

1. **Thương mại:** tính tồn cần khóa tại A1, A2 và tổng. Nêu khách hàng, chứng từ giao và số lượng cần xem xét. Vì sao TR-A01 không phải là một lần giao khách?
2. **Sản xuất:** tính lượng nguyên liệu còn lại, lượng tiêu hao, lô thành phẩm bị ảnh hưởng và số thành phẩm đã giao/còn tồn. Vì sao không được lấy 40 ống tiêu hao để suy rằng chỉ có 40 chiếc thành phẩm bị ảnh hưởng?
3. **Dịch vụ:** tính lượng vật tư còn tồn, số lượng và danh sách phiếu công việc/thiết bị cần kiểm tra lại. Nếu FSM chỉ giữ `WO-C12` và `SKU MAT-SEAL-01` mà không lưu lot, kết luận truy lô có đáng tin không?
4. **Fit-gap:** một ứng viên ERP chỉ cho xem tồn theo lô và lịch sử xuất kho, nhưng không có quan hệ nguyên liệu–lô thành phẩm hoặc vật tư–thiết bị. Đánh giá riêng từng mô hình: đạt/chưa đạt điều kiện bắt buộc? Cần bằng chứng hoặc giải pháp bổ sung nào?
5. **UAT:** nhân viên demo cho ra danh sách đúng mọi đối tượng nhưng đồng thời đưa thêm một khách chỉ mua lô SUP-L2606-B. Đây có phải Pass? Đề xuất test âm tính.
6. **Quản trị:** ai chốt quy tắc truy lô khi dữ liệu lịch sử thiếu? Ai chịu trách nhiệm kỹ thuật về mapping hoặc ETL? Ai ký kết quả UAT và quyết định chấp nhận rủi ro?

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

1. Sau nhập 100, chuyển 30, giao 40 từ A1 và 35 gồm 25 A1 + 10 A2: **A1 = 5, A2 = 20, tổng 25 ống**. CUS-A01/SH-A01 nhận 40; CUS-A02/SH-A02 nhận 35. TR-A01 chỉ chuyển vị trí/tồn trong cùng doanh nghiệp, không làm giảm lượng sở hữu.
2. Nguyên liệu còn **40 ống**, đã tiêu hao **25 + 15 = 40 ống**. FGLOT-B11 **50 chiếc**, FGLOT-B12 **30 chiếc**; **40 chiếc đã giao**, **40 chiếc còn tồn**. Vật tư dạng ống và thành phẩm dạng chiếc là hai đơn vị/đối tượng khác nhau; genealogy xác định ảnh hưởng chứ không lấy tỉ lệ 1:1.
3. Tồn **36 ống**, đã dùng **24 ống**. Các WO-C11/12/13 liên quan ASSET-C01/02/03 tại SITE-C01/02/03. Nếu FSM không lưu lot thực dùng hoặc không có nguồn có thể kiểm chứng khác, không thể xác nhận chính xác WO-C12 đã dùng lô nghi vấn; phải xử lý thiếu hụt dữ liệu và phạm vi rủi ro, không suy đoán.
4. Thương mại **có thể** đáp ứng phần cốt lõi nếu các dòng giao và chuyển kho có lô thực tế, truy ngược được và có kiểm soát hold/audit. Nhà máy **chưa đạt** vì thiếu genealogy nguyên vật liệu → lệnh → thành phẩm. Dịch vụ **chưa đạt** vì thiếu usage → work order → asset/site. Cần demo dữ liệu thật, tích hợp MES/FSM hoặc giải pháp đã có thiết kế, giá và UAT rõ ràng.
5. **Fail:** có kết quả dương tính giả, có thể gây thông báo/thu hồi nhầm. Thêm chứng từ lô SUP-L2606-B cùng SKU trong phạm vi thử, truy SUP-L2606-A và xác nhận không xuất hiện đối tượng chỉ nhận B.
6. Chủ dữ liệu/chủ quy trình K cùng QA và cấp chấp nhận rủi ro có thẩm quyền quyết định giới hạn và phương án xử lý; T chịu phần ETL/mapping kỹ thuật thuộc SOW, N hỗ trợ phần sản phẩm chuẩn; người dùng nghiệp vụ K ký UAT và người có thẩm quyền K chấp nhận rủi ro còn lại. Phân công cụ thể theo RACI/hợp đồng đã phê duyệt.

</details>

## 15. Checklist quyết định trước khi chọn ERP hoặc nghiệm thu lab

1. **Yêu cầu rõ phạm vi:** SKU/lô/serial, pháp nhân, kho, thời gian truy, hồ sơ cần xuất và các đối tượng chịu ảnh hưởng ở từng ngành.
2. **Dữ liệu có thể truy vết:** lô nguồn–nội bộ, receipt, movement, shipment, actual consumption, finished lot, service usage, customer/site/asset đều có khóa liên kết và dấu thời gian.
3. **Demo thực hiện được hai chiều:** từ lô nguồn tới đối tượng bị ảnh hưởng và từ đối tượng về lô nguồn, theo đúng dữ liệu kỳ vọng.
4. **Kiểm thử âm tính và ngoại lệ:** không kéo nhầm lô khác, không tạo lặp khi retry, xử lý được chuyển kho, đảo/hủy và genealogy nhiều-nhiều nếu có.
5. **Có hành động sau truy lô:** hold, danh sách giao/thiết bị cần xử lý, nhật ký thông báo, người duyệt và theo dõi đóng.
6. **Fit-gap và chi phí minh bạch:** phân loại đáp ứng chuẩn, cấu hình, tích hợp, tùy chỉnh hoặc chưa đáp ứng; ghi phụ thuộc, tiến độ và vận hành lâu dài.
7. **Chuyển đổi lịch sử an toàn:** đã đối soát dữ liệu mở và liên kết lịch sử, hoặc có kho tra cứu, ngoại lệ và quyết định chấp nhận được ghi rõ.
8. **Nghiệm thu có chủ sở hữu:** bộ UAT expected/actual, bằng chứng truy vết, người ký nghiệp vụ, runbook, SLA và kế hoạch hypercare.

**Kết luận nghiệp vụ:** cùng một yêu cầu “truy lô” không đồng nghĩa cùng một luồng dữ liệu. Doanh nghiệp thương mại cần biết **đã giao lô nào cho ai**; nhà máy cần biết **lô đầu vào đã tạo ra những lô thành phẩm nào**; doanh nghiệp dịch vụ cần biết **vật tư thuộc lô nào đã được dùng cho công việc và thiết bị nào**. Một giải pháp ERP chỉ nên được coi là đáp ứng sau khi chứng minh được đúng chuỗi quan hệ của doanh nghiệp, kèm bằng chứng kiểm thử, đối soát và khả năng xử lý sự cố sau go-live.
