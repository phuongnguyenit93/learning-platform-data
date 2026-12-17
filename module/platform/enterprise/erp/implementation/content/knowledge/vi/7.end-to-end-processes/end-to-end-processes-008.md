# Giao dịch liên đơn vị cùng đối chiếu hai phía

## 1. Bối cảnh: một giao dịch, hai phía ghi nhận

Trong một doanh nghiệp có nhiều công ty hoặc đơn vị vận hành, các bên có thể mua bán hàng hóa, cung cấp dịch vụ, điều chuyển hàng tồn kho, phân bổ chi phí hoặc thanh toán hộ nhau. Một giao dịch nội bộ có thể trở thành **hai chuỗi chứng từ và hai bộ số liệu**: bên bán có đơn bán, xuất hàng, hóa đơn và công nợ phải thu; bên mua có đơn mua, nhận hàng, hóa đơn phải trả và thanh toán. Khi một phía xử lý khác thời điểm hoặc khác quy tắc, hai bên rất dễ có số liệu không khớp dù từng bên báo giao dịch của mình “đã hoàn tất”.

Trong phạm vi **ERP_IMPLEMENTATION**, triển khai quy trình liên đơn vị phải được xem là một luồng **xuyên suốt (end-to-end)**: khảo sát quy trình và chênh lệch, lựa chọn phương án chuẩn/cấu hình, thiết lập đơn vị và quyền, thiết kế tích hợp, chuyển và đối soát số liệu, kiểm thử liên phòng ban, chạy thử chuyển đổi hệ thống và nghiệm thu. Khả năng tạo được một hóa đơn nội bộ mới chỉ chứng minh một phần rất nhỏ của quy trình.

Bài này tập trung vào **giao dịch liên đơn vị cùng đối chiếu hai phía**: hai bên cùng nhận diện một nghiệp vụ, theo dõi trạng thái tương ứng, đối chiếu chứng từ và số dư, phân tích sai lệch, xử lý theo thẩm quyền, rồi khóa kết quả có bằng chứng.

### Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt giao dịch giữa **hai pháp nhân** với giao dịch giữa các chi nhánh hoặc bộ phận trong **cùng một pháp nhân**, từ đó chọn luồng kế toán và đối chiếu phù hợp.
2. Mô hình hóa giao dịch liên đơn vị từ yêu cầu mua/bán, giao–nhận, hóa đơn, công nợ đến thanh toán và đối chiếu.
3. Thiết lập khóa tham chiếu, dữ liệu đối tác nội bộ, quy tắc thời điểm ghi nhận và kiểm soát phân quyền.
4. Đối chiếu công nợ **phải thu – phải trả (AR/AP)**, số lượng, giá trị, trạng thái chứng từ và tiền tệ bằng một mẫu số liệu kiểm chứng được.
5. Phân tích chênh lệch do nhận hàng thiếu, hàng bị từ chối, hóa đơn điều chỉnh, lệch kỳ, tỷ giá, giao diện gửi trùng hoặc thiếu chứng từ.
6. Xây dựng các ca SIT/UAT, tiêu chí đối soát và hồ sơ bàn giao vận hành cho quy trình liên đơn vị.

## 2. Thuật ngữ và phạm vi nghiệp vụ

| Khái niệm | Ý nghĩa | Hệ quả khi triển khai ERP |
| --- | --- | --- |
| **Intercompany** – giao dịch liên công ty | Giao dịch giữa các **pháp nhân khác nhau** trong cùng một tập đoàn hoặc nhóm doanh nghiệp | Mỗi bên có sổ kế toán, nghĩa vụ báo cáo và chứng từ riêng; có thể có AR/AP đối ứng và điều chỉnh khi hợp nhất |
| **Intracompany / inter-branch** – giao dịch nội bộ cùng pháp nhân | Điều chuyển hoặc phân bổ giữa chi nhánh, nhà máy, phòng ban thuộc cùng một pháp nhân | Có thể dùng chuyển kho, bút toán phân bổ hoặc sổ nội bộ; không mặc định phát sinh doanh thu và hóa đơn mua bán giữa hai pháp nhân |
| **Đơn vị bán / cung cấp (selling entity)** | Pháp nhân cung cấp hàng hóa hoặc dịch vụ | Phát hành chứng từ bán theo quy định áp dụng, theo dõi phải thu và giao hàng |
| **Đơn vị mua / nhận (buying entity)** | Pháp nhân nhận hàng hóa hoặc dịch vụ | Tiếp nhận, kiểm tra, ghi nhận nghĩa vụ phải trả theo chính sách và quy định áp dụng |
| **Đối tác nội bộ (intercompany business partner)** | Bản ghi khách hàng/nhà cung cấp liên kết với công ty đối ứng | Cần mã, pháp nhân, điều khoản giao dịch, tiền tệ và tài khoản kế toán được ánh xạ nhất quán |
| **Đối chiếu hai phía (bilateral reconciliation)** | So sánh số liệu và trạng thái do **cả hai bên** xác nhận | Phải có tham chiếu chung và quy tắc so sánh cùng phạm vi, kỳ, loại chứng từ, tiền tệ |
| **Loại trừ hợp nhất (consolidation elimination)** | Điều chỉnh phục vụ báo cáo tài chính hợp nhất để loại trừ ảnh hưởng giao dịch nội bộ theo chuẩn mực áp dụng | Là bước khác với đối chiếu; không được dùng bút toán loại trừ để che giấu chênh lệch chưa giải thích |
| **Hàng đang vận chuyển (goods in transit)** | Hàng đã rời bên gửi nhưng chưa hoàn tất điều kiện nhận/chuyển quyền theo chính sách | Cần quy tắc ngày cut-off, trạng thái và hạch toán phù hợp để tránh mất hoặc nhân đôi giá trị |

**Phải xác định đúng pháp nhân trước khi thiết kế.** Nếu kho A và kho B thuộc cùng công ty, luồng chuyển kho có thể không có cặp hóa đơn bán/mua và AR/AP. Nếu công ty A bán cho công ty B độc lập về pháp lý trong cùng tập đoàn, thường cần xem xét giao dịch mua bán, thuế, chứng từ và số dư đối ứng theo quy định liên quan. Bài này chủ yếu dùng tình huống **hai pháp nhân A và B**, đồng thời chỉ ra điểm khác biệt với điều chuyển trong cùng pháp nhân.

Các chính sách về hóa đơn, thuế, chuyển quyền sở hữu, giá giao dịch liên kết, tiền tệ ghi sổ và chuẩn mực kế toán **phụ thuộc doanh nghiệp và khu vực pháp lý**. Ví dụ trong bài không thay thế quyết định của kế toán, thuế, pháp chế hay chính sách đã phê duyệt.

## 3. Quy trình end-to-end và hai điểm nhìn phải khớp nhau

Một giao dịch liên công ty không phải hai giao dịch độc lập bất kỳ; mỗi phía phải duy trì được liên hệ đến **cùng sự kiện kinh doanh**.

~~~mermaid
flowchart TB
    A["Chính sách và hợp đồng giao dịch nội bộ"] --> B["Bên B tạo đơn mua nội bộ"]
    B --> C["Bên A nhận yêu cầu, tạo đơn bán"]
    C --> D["Bên A soạn, xuất và giao hàng"]
    D --> E["Bên B nhận, kiểm tra số lượng/chất lượng"]
    E --> F["Bên A phát hành hóa đơn và điều chỉnh nếu có"]
    F --> G["Bên B tiếp nhận, đối chiếu hóa đơn và ghi nhận phải trả"]
    G --> H["Bên A ghi nhận phải thu; bên B ghi nhận phải trả"]
    H --> I["Đối chiếu hai phía: chứng từ, số lượng, giá trị, kỳ, tiền tệ"]
    I --> J{"Có chênh lệch?"}
    J -- "Có" --> K["Phân tích nguyên nhân, giao trách nhiệm, xử lý có chứng từ"]
    K --> I
    J -- "Không / ngoại lệ được duyệt" --> L["Thanh toán, cấn trừ và đối chiếu số dư"]
    L --> M["Khóa kỳ, xác nhận giữa hai bên và cung cấp dữ liệu hợp nhất"]
~~~

Sơ đồ thể hiện luồng tham khảo, **không ấn định một trình tự ghi sổ cho mọi doanh nghiệp**. Trong thực tế thời điểm phát hành hóa đơn, thời điểm ghi nhận phải thu/phải trả, xác định sở hữu hàng đang vận chuyển và việc thanh toán có thể khác nhau. Các thời điểm đó phải được **chốt trong thiết kế To-Be**, đối chiếu với yêu cầu pháp lý và các sự kiện kế toán thực tế.

### 3.1. Nhiệm vụ của hai phía

| Bước | Bên A – bán/cung cấp | Bên B – mua/nhận | Điểm ghép và kiểm soát |
| --- | --- | --- | --- |
| Điều khoản giao dịch | Xác nhận hàng/dịch vụ, giá, giao hàng, công ty mua | Xác nhận nhu cầu, điều khoản thanh toán, người duyệt | Mã pháp nhân, hợp đồng/thoả thuận, danh mục hàng, loại thuế/tiền tệ |
| Đơn đặt | Tạo đơn bán nội bộ (SO) hoặc chứng từ tương đương | Tạo đơn mua nội bộ (PO) | SO tham chiếu PO, cùng mã nghiệp vụ liên công ty |
| Thực hiện | Xuất hàng, bàn giao hoặc hoàn thành dịch vụ | Nhận hàng, nghiệm thu/kiểm tra | Số lượng xuất, nhận, chấp nhận, trả lại, trạng thái vận chuyển |
| Hóa đơn | Phát hành hóa đơn và ghi nhận theo chính sách | Nhận hóa đơn, đối chiếu đơn mua/biên bản nhận | Mã hóa đơn, dòng hàng, giá, kỳ, tiền tệ, thuế và điều chỉnh |
| Công nợ | Theo dõi phải thu từ B | Theo dõi phải trả cho A | Số dư và chứng từ đối ứng, ngày đến hạn, khoản tranh chấp |
| Thanh toán/cấn trừ | Ghi nhận thu tiền hoặc cấn trừ | Ghi nhận chi tiền hoặc cấn trừ | Số tiền, ngày giá trị, phí/tỷ giá, chứng từ ngân hàng |
| Đóng kỳ | Xác nhận số liệu đã đối chiếu | Xác nhận số liệu đã đối chiếu | Biên bản song phương và các điều chỉnh/ngoại lệ |

**Điểm cốt lõi:** một phía nói “đã hoàn tất” chưa đủ. Ví dụ A đã xuất hóa đơn nhưng B chưa nhận hàng, hai bên cần thấy được **lý do chênh lệch trạng thái** cùng người phụ trách và thời hạn xử lý.

## 4. Dữ liệu nền phải được thống nhất trước khi chạy giao dịch

ERP chỉ tự động hóa đối ứng hiệu quả khi dữ liệu nền không mâu thuẫn.

### 4.1. Cấu hình tổ chức và đối tác nội bộ

Cần thống nhất ít nhất:

- **Pháp nhân và công ty ghi sổ:** mã, đơn vị trực thuộc, sổ cái, năm/kỳ tài chính, tiền tệ chức năng, phạm vi quyền.
- **Bên đối ứng:** một công ty B xuất hiện dưới tư cách khách hàng ở A và có thể là công ty/nhà cung cấp nội bộ ở luồng ngược lại; tránh ánh xạ nhầm đối tác ngoài tập đoàn.
- **Tài khoản kế toán:** nhóm phải thu nội bộ, phải trả nội bộ, tài khoản trung gian hoặc clearing, doanh thu/chi phí nội bộ theo chính sách được duyệt.
- **Hàng hóa/dịch vụ:** mã chuẩn hoặc bảng ánh xạ mã, đơn vị tính, phương pháp quy đổi, trạng thái quản lý lô/serial.
- **Giá và điều khoản:** giá giao dịch liên kết được phê duyệt, tiền tệ, cách làm tròn, thời hạn thanh toán, điều kiện giao hàng và trách nhiệm vận chuyển.
- **Mã thuế và chứng từ:** áp dụng theo pháp nhân, nước sở tại và bản chất giao dịch; phải xác định bên có thẩm quyền kiểm tra.
- **Quy tắc thời điểm:** thời điểm nhận doanh thu, ghi nhận hàng, phát sinh phải thu/phải trả, xử lý hàng đi đường, khóa kỳ.
- **Phân quyền:** ai tạo, ai duyệt, ai điều chỉnh, ai thực hiện thanh toán/cấn trừ, ai có quyền xem công ty khác.

Không sao chép nguyên mọi dữ liệu master của A sang B nếu hai bên có quy tắc pháp lý hoặc quy trình khác nhau; thay vào đó cần **khóa tham chiếu chuẩn và bảng ánh xạ có quản lý phiên bản**.

### 4.2. Khóa truy vết chung cho hai phía

Một thiết kế dữ liệu tham khảo:

| Trường | Ví dụ giả định | Ý nghĩa |
| --- | --- | --- |
| Mã giao dịch liên công ty | IC-2026-0042 | ID xuyên hệ thống, không trùng giữa các cặp công ty |
| Bên bán / bên mua | A01 / B02 | Cặp pháp nhân có hướng giao dịch rõ ràng |
| Tham chiếu PO/SO | PO-B-042 / SO-A-086 | Ghép chứng từ đặt mua và nhận bán |
| Tham chiếu giao/nhận | DN-A-025 / GR-B-031 | Ghép sự kiện giao và nhận |
| Tham chiếu hóa đơn | INV-A-017 | Số hóa đơn có thuộc tính pháp nhân phát hành |
| Tham chiếu điều chỉnh | CN-A-003 | Credit note/điều chỉnh liên hệ hóa đơn gốc |
| Dòng chứng từ | IC-2026-0042-L01 | Khóa dòng, dùng khi một hóa đơn có nhiều mặt hàng |
| Ngày nghiệp vụ / ngày ghi sổ | Ngày thực hiện và kỳ ghi sổ riêng | Giải thích lệch kỳ |
| Tiền tệ giao dịch / tiền tệ sổ | VND / VND trong ví dụ | So sánh cùng đồng tiền và cùng cơ sở |
| Trạng thái hai phía | A: Invoiced; B: Received/Invoice on hold | Phát hiện chậm tiến độ hoặc ngoại lệ |
| Tham chiếu tích hợp | MSG-IC-042 | Chống tạo trùng khi giao diện gửi lại |

Nếu dùng nhiều hệ thống ERP, nên dùng **khóa tổng hợp có thông tin pháp nhân + mã tài liệu + loại tài liệu + dòng + phiên bản** hoặc một ID toàn cục tương đương. Không chỉ ghép theo “số hóa đơn 017” vì các pháp nhân có thể dùng chuỗi số trùng nhau. Khóa kỹ thuật để chống gửi trùng và khóa nghiệp vụ để đối soát có thể khác nhau nhưng phải có cách truy ngược.

## 5. Ví dụ xuyên suốt: bán hàng nội bộ, hàng bị từ chối và điều chỉnh công nợ

Tất cả mã, số và ngày trong phần này **đều là giả định phục vụ học tập**, các phép thử không đại diện cho một chính sách thuế hay chuẩn mực ghi sổ cụ thể. Để đơn giản, giá trị tính **trước thuế**, không xét thuế và phí vận chuyển; hai pháp nhân dùng đồng VND. Phần ghi nhận kế toán cụ thể phải được xác định bởi chính sách thực tế.

### 5.1. Dữ liệu đầu vào và các sự kiện

**Công ty A** bán vật tư VT-101 cho **Công ty B** theo một hợp đồng nội bộ. A nhận đơn PO-B-042, tạo đơn SO-A-086; giá giao dịch đã được chấp thuận là **2.000.000 đồng/cái**.

| Mốc | Dữ kiện giả định | Giá trị tính toán |
| --- | --- | --- |
| Đặt hàng | B mua 100 cái | 100 × 2.000.000 = **200.000.000 đồng** |
| Giao hàng | A xuất 100 cái theo DN-A-025 | Giá trị giao theo giá nội bộ: 200.000.000 đồng |
| Kiểm nhận | B kiểm 100 cái, **chấp nhận 96**, từ chối 4 vì lỗi chất lượng | Hàng được chấp nhận: 96 × 2.000.000 = **192.000.000 đồng** |
| Hóa đơn ban đầu | A phát hành INV-A-017 cho 100 cái | **200.000.000 đồng** trước điều chỉnh |
| Phần tranh chấp | 4 cái không được chấp nhận | 4 × 2.000.000 = **8.000.000 đồng** |
| Điều chỉnh đã thống nhất | A phát hành CN-A-003 giảm đúng 4 cái, B nhận chứng từ hợp lệ | **Giảm 8.000.000 đồng** ở hai phía |
| Giá trị ròng sau điều chỉnh | Hai bên xác nhận còn 96 cái đủ điều kiện thanh toán | **192.000.000 đồng** |

Việc B từ chối 4 cái là **sự kiện chất lượng và giao nhận**, không tự động là bút toán giảm nợ. Cả hai bên phải xử lý đúng quy trình trả hàng/chứng từ điều chỉnh và quy tắc thời điểm ghi nhận. Đối với 4 cái, dữ liệu cần ghi rõ “cách ly/chờ hoàn trả”, quyền sở hữu và chứng từ xử lý; không mặc nhiên tính chúng là tồn khả dụng của B.

### 5.2. Kịch bản điều phối ở hai phía

1. **B đặt mua:** PO-B-042 tạo bởi người mua, người có thẩm quyền phê duyệt. A nhận thông tin và sinh SO-A-086; đối chiếu mã hàng, đơn vị tính, giá và pháp nhân.
2. **A xuất hàng:** phát sinh DN-A-025, tham chiếu SO và ID IC. Sự kiện tích hợp gửi đi có mã duy nhất và trạng thái gửi/nhận.
3. **B kiểm nhận:** nhận vật lý đủ 100, QC xác nhận 96 đạt và 4 bị từ chối; hệ thống phân biệt **đã đến**, **được chấp nhận** và **tồn khả dụng**.
4. **A phát hành INV-A-017:** theo giả định A phát hành hóa đơn 100 cái trước khi có kết quả QC cuối cùng. B có cơ chế nhận và **giữ phần đang tranh chấp** theo chính sách đã duyệt.
5. **Hai bên cùng phát hiện lệch:** đối chiếu giao/nhận cho thấy A đã giao 100, B chỉ chấp nhận 96; lập biên bản lỗi/điều chỉnh và xác định người chịu trách nhiệm xử lý.
6. **A tạo CN-A-003, B ghi nhận:** giảm 8.000.000 đồng khi chứng từ hợp lệ và điều kiện ghi nhận thỏa mãn; B xác nhận trạng thái 4 cái từ chối và quy trình hoàn trả/tiêu hủy theo thẩm quyền.
7. **Đối chiếu sau điều chỉnh:** công nợ phải thu ròng của A đối với B và công nợ phải trả ròng của B đối với A cho **cùng tập chứng từ** đều là 192.000.000 đồng, trước thanh toán.
8. **Thanh toán:** nếu B thanh toán đúng 192.000.000 đồng, A nhận đúng số tiền, không có khoản khác cùng phạm vi và đã hạch toán đối ứng, số dư mở của cặp chứng từ về 0. Hai bên lưu dấu vết đối chiếu và xác nhận.

### 5.3. Bảng đối chiếu theo chứng từ – trước và sau điều chỉnh

Bảng giả định sau sử dụng **giá trị công nợ theo nghĩa số tiền dương** (không dùng dấu Nợ/Có kế toán), cùng VND, cùng phạm vi chứng từ, cùng thời điểm đóng sổ. Trước khi có chứng từ điều chỉnh, hai bên đã ghi nhận hóa đơn ban đầu đầy đủ nhưng 8 triệu đang bị giữ xử lý.

| Thời điểm | Phải thu A từ B | Phải trả B cho A | Chênh A – B | Ý nghĩa |
| --- | ---: | ---: | ---: | --- |
| Sau khi cả hai ghi nhận INV-A-017 | 200.000.000 | 200.000.000 | 0 | Công nợ ghi sổ khớp nhưng **chưa chứng minh** giao/nhận đạt |
| Sau CN-A-003 được hai bên ghi nhận | 192.000.000 | 192.000.000 | 0 | Công nợ khớp với 96 cái được chấp nhận; 4 cái được theo dõi riêng |
| Sau thanh toán 192.000.000 và hạch toán đối ứng hợp lệ | 0 | 0 | 0 | Đóng số dư cho giao dịch này |

**Cảnh báo thiết kế:** một chính sách kế toán hợp lệ khác có thể khiến B **chưa ghi nhận hóa đơn ban đầu** cho đến khi hoàn tất kiểm nhận, hoặc ghi vào tài khoản chờ xử lý. Khi đó số công nợ A/B tạm lệch và phải báo trạng thái, nguyên nhân, kỳ, chứng từ tương ứng; **không ép ghi giả dữ liệu** chỉ để làm hai cột bằng nhau. Kết quả đối chiếu phải đúng **cơ sở ghi nhận đã được duyệt**.

**Điểm kiểm tra độc lập:** số lượng chấp nhận ròng = 100 − 4 = **96**; giá trị chấp nhận = 96 × 2.000.000 = **192.000.000**; chênh lệch hóa đơn = 200.000.000 − 192.000.000 = **8.000.000**. Đối chiếu công nợ bằng 0 sau thanh toán **không có nghĩa hàng bị từ chối đã được xử lý vật lý xong**; cần chứng từ đóng ngoại lệ kho/QC riêng.

### 5.4. Không đồng nhất đối chiếu AR/AP với đối chiếu toàn bộ giao dịch

Trong thời điểm **A phải thu = B phải trả = 200 triệu**, vẫn có thể có vấn đề: hàng được chấp nhận chỉ 96/100, phần 4 cái bị từ chối, doanh nghiệp chưa có credit note và A/B có thể chưa thống nhất ai sở hữu hàng đó. Bởi vậy cần hai lớp kiểm tra:

- **Đối chiếu nghiệp vụ:** đơn, giao hàng, kiểm nhận, trả hàng, dịch vụ nghiệm thu, số lượng và trạng thái.
- **Đối chiếu tài chính:** hóa đơn/điều chỉnh, phải thu/phải trả, kỳ ghi sổ, tiền tệ, tỷ giá và thanh toán/cấn trừ.

Một giao dịch chỉ thực sự đủ điều kiện đóng khi cả những khác biệt **có ảnh hưởng trọng yếu** đều được giải thích và xử lý theo chính sách hoặc có ngoại lệ được phê duyệt, không chỉ khi hai tổng tiền trùng nhau.

## 6. Những trạng thái cần quản lý ở từng bước

Một ERP có thể cho hai bên dùng chung hệ thống hoặc mỗi bên dùng một hệ thống khác nhau. Dù kiến trúc nào, cần có **bản đồ trạng thái đối ứng**; mỗi trạng thái phải tương ứng với sự kiện có bằng chứng.

| Đối tượng | Trạng thái minh họa | Sự kiện/bằng chứng để chuyển trạng thái |
| --- | --- | --- |
| Đơn mua/đơn bán nội bộ | Draft → Approved → Partially Fulfilled → Closed | Phê duyệt, xác nhận đơn, thực hiện một phần/đủ |
| Chứng từ giao nhận | Created → Shipped → In Transit → Received → Accepted/Rejected | Phiếu xuất, vận đơn, biên bản nhận, QC |
| Hóa đơn | Proposed → Issued/Posted → Received → Matched/On Hold → Adjusted | Hóa đơn, bút toán, đối chiếu, credit note |
| Công nợ | Open → Partially Settled → Settled | Bút toán AR/AP, phân bổ thanh toán/cấn trừ |
| Đối chiếu song phương | Pending → Matched / Variance → Resolved / Approved Exception → Signed Off | Kết quả so khớp, biên bản xử lý, người ký |

Những tên trạng thái chỉ là **mô hình tham khảo**. Khi fit–gap, cần xác định trạng thái nào có sẵn trong ERP, trạng thái nào cấu hình được, trạng thái nào phải lưu ở hệ thống quản lý đối chiếu hoặc báo cáo trung gian. Tránh tạo một trạng thái “Completed” duy nhất không biết đã giao, đã nhận, đã lập hóa đơn hay đã thanh toán.

## 7. Thiết kế đối chiếu song phương: từ giao dịch đến số dư

### 7.1. Điều kiện tiên quyết trước khi so sánh

Chỉ nên so sánh số liệu khi biết **cùng một đối tượng và cùng một cơ sở**:

1. **Cặp pháp nhân và hướng giao dịch:** A bán cho B khác B bán cho A.
2. **Cùng phạm vi đối chiếu:** kỳ, phân hệ, loại chứng từ và giao dịch được đưa vào hay loại trừ.
3. **Cùng mức chi tiết:** hóa đơn gốc/credit note/dòng chứng từ/đợt thanh toán hoặc số dư tổng hợp có thể drill-down.
4. **Cùng cơ sở giá trị:** trước thuế, thuế, tổng phải thanh toán phải tách rõ; không so tổng hóa đơn đã bao gồm thuế với số hàng trước thuế.
5. **Cùng tiền tệ so sánh:** ưu tiên **tiền tệ giao dịch** khi có thể; nếu quy đổi phải ghi tỷ giá, ngày, loại tỷ giá và chính sách.
6. **Cùng thời điểm chốt:** chênh do chưa đồng bộ hoặc do khóa kỳ khác nhau cần ghi trạng thái đang chờ, không đẩy thành bút toán chỉnh giả.

**Một phía tự xuất báo cáo rồi tự đánh dấu “đã khớp” không phải đối chiếu hai phía.** Cần xác nhận của bên đối ứng hoặc bằng chứng hệ thống đã đối chiếu dữ liệu do cả hai bên cung cấp, với quyền duyệt theo quy định.

### 7.2. Các cấp đối chiếu

| Cấp | So sánh gì | Phát hiện điển hình |
| --- | --- | --- |
| **L0 – Master data** | Cặp pháp nhân, mã đối tác, mã hàng, tỷ lệ quy đổi, tài khoản nội bộ | Giao dịch bị gán vào sai đơn vị hoặc sai đối tác |
| **L1 – Chứng từ** | ID IC, PO–SO, DN–GR, hóa đơn/credit note, thanh toán | Thiếu chứng từ, không ghép được, gửi trùng |
| **L2 – Dòng và trạng thái** | Mã hàng, số lượng, QC, giá, lô, giao thiếu/trả hàng | Hàng xuất 100 nhưng nhận 96, sai đơn vị tính |
| **L3 – Bút toán và công nợ** | AR/AP, ngày ghi sổ, phân bổ thanh toán, loại thuế, tiền tệ | Chênh tổng tiền, chênh kỳ, một phía chưa hạch toán |
| **L4 – Tổng hợp theo kỳ/cặp** | Số dư phải thu/phải trả và chi tiết giải trình chênh | Phục vụ close kỳ và dữ liệu hợp nhất |

Các cấp có quan hệ bổ sung. Nếu L4 bằng nhau nhưng L1 còn hóa đơn chưa ghép và bút toán bù trừ chéo, vẫn có rủi ro dữ liệu: tổng khớp **do hai lỗi triệt tiêu nhau**.

### 7.3. Công thức chênh lệch

Với cùng **cặp A bán – B mua**, cùng tiền tệ và thời điểm, quy đổi các số dư về **giá trị dương của nghĩa vụ còn mở**:

- **Số dư phải thu nội bộ A→B:** tổng hóa đơn bán được ghi nhận − các điều chỉnh giảm hợp lệ − khoản thanh toán/cấn trừ đã phân bổ (cộng các điều chỉnh tăng hợp lệ nếu có).
- **Số dư phải trả nội bộ B→A:** tổng hóa đơn mua được ghi nhận − các điều chỉnh giảm hợp lệ − khoản thanh toán/cấn trừ đã phân bổ (cộng các điều chỉnh tăng hợp lệ nếu có).
- **Chênh lệch cần giải thích = AR nội bộ A→B − AP nội bộ B→A.**

Trong báo cáo sổ cái thô, phải thu thường là dư Nợ và phải trả thường là dư Có; **không cộng trực tiếp số có dấu** khi biểu diễn hai nghĩa vụ song song. Quy tắc chuẩn hóa dấu phải được tài liệu hóa, kiểm thử với cả chứng từ đảo, trả hàng, số dư âm và các tài khoản clearing.

### 7.4. Ví dụ đối chiếu nhiều chứng từ trong cùng kỳ

Đây là **một bài tập minh họa khác** với giao dịch IC-2026-0042 bên trên. Tất cả dòng cùng cặp A→B, cùng đồng VND, cùng kỳ và giá trị công nợ dương chưa thanh toán:

| ID giao dịch | AR A→B | AP B→A | Chênh A − B | Tình trạng cần kiểm tra |
| --- | ---: | ---: | ---: | --- |
| IC-101 | 192.000.000 | 192.000.000 | 0 | Khớp |
| IC-102 | 75.000.000 | 65.000.000 | +10.000.000 | Một phía có thể thiếu credit note/chứng từ 10 triệu |
| IC-103 | 30.000.000 | 0 | +30.000.000 | B chưa ghi nhận hoặc thiếu chứng từ đối ứng |
| **Tổng** | **297.000.000** | **257.000.000** | **+40.000.000** | Phải giải thích theo từng dòng |

Kết luận hợp lệ: **chênh lệch quan sát được là 40 triệu đồng**, không mặc nhiên là sai sót kế toán 40 triệu cần hạch toán điều chỉnh. Nếu IC-103 là hóa đơn cuối kỳ A đã ghi nhưng B được phép ghi kỳ sau theo quy tắc phù hợp, thì có thể là **timing difference** có chứng cứ; nếu không có ID ghép, phải điều tra. Với IC-102 không được tự tạo credit note hoặc bút toán 10 triệu khi chưa biết bên nào ghi nhận đúng.

### 7.5. Đối chiếu thanh toán và cấn trừ

AR/AP có thể khớp trước thanh toán nhưng không khớp sau thanh toán nếu:

- B đã chi tiền, A chưa ghi nhận vào công nợ đúng đối tác hoặc chưa nhận được tiền.
- Ngày giá trị ngân hàng và ngày hạch toán khác kỳ.
- Phí chuyển tiền, tỷ giá thực nhận hoặc khoản khấu trừ được xử lý không thống nhất.
- Hai chiều công nợ A↔B được **cấn trừ** nhưng chưa có thỏa thuận/quyền phê duyệt hoặc một phía chưa ghi nhận.
- Một khoản thanh toán được phân bổ sai cho hóa đơn khác hoặc thanh toán hộ pháp nhân thứ ba.

Phải tách **đối chiếu giao dịch thanh toán** với **đối chiếu số dư công nợ**. Cấn trừ pháp lý và hạch toán phải tuân thủ chính sách/quy định thực tế; không tự ghi net-off chỉ để bảng AR/AP bằng nhau.

## 8. Các nguyên nhân lệch điển hình và cách xử lý

| Nhóm lệch | Dấu hiệu tại hai phía | Điều tra và bước xử lý đúng |
| --- | --- | --- |
| **Lệch thời điểm** | A đã xuất hóa đơn cuối tháng, B nhận/ghi sổ kỳ sau | Kiểm tra thời điểm phát sinh, chứng từ, điều kiện ghi nhận và cut-off; đánh dấu timing có owner |
| **Giao thiếu, hàng lỗi** | Số lượng xuất, nhận và chấp nhận khác nhau | Đối chiếu DN/GR/QC; thống nhất trả hàng hoặc điều chỉnh hợp lệ; cập nhật kho, hóa đơn, AR/AP |
| **Sai giá/đơn vị tính** | 100 hộp bị B nhập thành 100 cái, hoặc giá không cùng đơn vị | Kiểm tra master, hệ số quy đổi, bảng giá và quyền sửa; sửa chứng từ theo quy trình |
| **Thiếu hoặc trùng hóa đơn** | A có invoice, B không có hoặc B có hai chứng từ cùng mã | Kiểm tra hàng đợi tích hợp, unique key, phiên bản và log; bổ sung/đảo giao dịch có chứng cứ |
| **Credit note chỉ ở một bên** | A giảm AR, B chưa giảm AP (hoặc ngược lại) | Truy chứng từ gốc, thời điểm nhận và tình trạng ghi sổ; xử lý theo kỳ được phép |
| **Sai đối tác/pháp nhân** | AR ghi cho công ty C thay vì B | Kiểm tra mã đối ứng, danh mục và quyền; sửa phân loại có kiểm toán |
| **Khác thuế/điều kiện pháp lý** | Tổng hóa đơn hoặc phần thuế có khác biệt | Tách trước thuế/thuế; hỏi kế toán, thuế và pháp chế trước khi ghi điều chỉnh |
| **Khác tiền tệ/tỷ giá** | A ghi VND, B ghi USD, quy đổi tại các ngày khác | So tiền tệ giao dịch trước; phân biệt chênh kinh tế và chênh quy đổi |
| **Thanh toán chưa phân bổ** | A nhận tiền nhưng AR chưa giảm, B đã giảm AP | Kiểm tra chứng từ ngân hàng, mã tham chiếu, khoản đang chờ phân bổ |
| **Sửa dữ liệu trực tiếp** | Một phía thay số dư không có chứng từ nguồn | Đối chiếu audit log, lịch sử thao tác; khôi phục kiểm soát và điều chỉnh có phê duyệt |

**Quy tắc:** trước khi sửa số, xác định **bên nào đúng theo chứng từ nguồn và chính sách**. Không được lấy trung bình, chọn số nhỏ hơn hoặc tự ép một phía bằng phía còn lại vì kết quả “nhìn đẹp”.

## 9. Ba trường hợp khó: hàng đi đường, khác kỳ và khác tiền tệ

### 9.1. Hàng xuất kỳ này, bên mua nhận kỳ sau

**Ví dụ giả định:** Công ty A bàn giao hàng vào ngày **31/12**, bên B chỉ kiểm nhận vào ngày **02/01**. Theo điều khoản giao hàng và chính sách kế toán đang áp dụng, thời điểm chuyển quyền/ghi nhận có thể ở ngày 31/12, 02/01 hoặc một sự kiện khác được xác định hợp lệ. Các doanh nghiệp phải thống nhất:

1. Ai sở hữu hàng **ngày 31/12** và tài khoản nào phản ánh hàng đang vận chuyển nếu cần.
2. Bên nào có nghĩa vụ ghi nhận doanh thu, giá vốn, hàng tồn kho, phải thu/phải trả vào kỳ nào.
3. Trường hợp chưa đủ điều kiện ghi sổ, việc giải thích chênh lệch giữa hai phía phải được lưu bằng **chứng từ và sự kiện cut-off**, không chỉ chú thích “đang đi đường”.
4. Khi hàng đến ngày 02/01, đối chiếu khớp trạng thái, kiểm tra không ghi trùng tồn kho hoặc công nợ.

**Không nên tự ấn định** “A xuất là B phải ghi tồn ngay”; quyền sở hữu, điều khoản giao nhận và chính sách kế toán quyết định điểm ghi nhận hợp lệ.

### 9.2. Lệch kỳ ghi nhận và khóa sổ

Một phía có thể đã khóa kỳ tháng 12 còn phía kia chưa hạch toán credit note. Cách xử lý tùy tình huống:

- Kiểm tra ngày chứng từ, ngày phát sinh nghiệp vụ, ngày ghi sổ và thời điểm hai bên nhận thông tin.
- Làm rõ chứng từ có thực sự thuộc kỳ đã khóa theo chính sách và quy định kế toán không.
- Nếu cần điều chỉnh kỳ cũ, thực hiện thủ tục mở/điều chỉnh sau khóa theo quyền và chính sách; nếu thuộc kỳ sau, lập **reconciling item** có mã, số tiền, hạn dự kiến và bằng chứng.
- Không thay ngày chứng từ để “đưa về cùng kỳ” khi không có căn cứ.

Trong báo cáo đóng kỳ, nên tách chênh lệch **cần sửa** với chênh lệch **thời điểm có căn cứ**. Cả hai đều phải có người chịu trách nhiệm xác nhận, nhưng không nhất thiết dẫn tới cùng một bút toán.

### 9.3. Hai công ty có tiền tệ chức năng khác nhau

**Ví dụ giả định độc lập:** A dùng VND làm tiền tệ chức năng; B dùng USD, nhưng giao dịch nội bộ được định giá và thanh toán bằng **10.000 USD**. A tạm quy đổi 10.000 USD theo tỷ giá minh họa **25.000 VND/USD** thành 250.000.000 VND tại một thời điểm; B ghi nhận 10.000 USD theo chính sách của mình. Không thể kết luận “250 triệu khác 10 nghìn nên lệch”.

Muốn so sánh phải giữ rõ:

| Mục | A | B |
| --- | --- | --- |
| Tiền tệ giao dịch | USD | USD |
| Giá trị gốc của giao dịch | 10.000 USD | 10.000 USD |
| Tiền tệ chức năng | VND | USD |
| Giá trị sổ tại thời điểm ví dụ | 250.000.000 VND | 10.000 USD |
| Tỷ giá/đánh giá lại cuối kỳ | Theo chính sách A và chuẩn mực áp dụng | Theo chính sách B và chuẩn mực áp dụng |

Đối chiếu trước hết ở **10.000 USD** và các khoản điều chỉnh hợp lệ. Sau đó xử lý phần **quy đổi, đánh giá lại và chênh lệch tỷ giá** theo quy tắc kế toán của từng pháp nhân. Khi hợp nhất có thể cần các điều chỉnh tỷ giá/loại trừ theo chính sách hợp nhất; không ép số VND của A bằng số USD của B.

## 10. Đối chiếu liên công ty và loại trừ khi hợp nhất là hai việc khác nhau

Đối chiếu song phương trả lời: **A nói B còn phải trả bao nhiêu, B nói mình còn nợ A bao nhiêu, vì sao?** Loại trừ hợp nhất trả lời: **khi lập báo cáo của toàn nhóm doanh nghiệp, những doanh thu, chi phí, công nợ và lãi nội bộ nào phải được loại trừ/điều chỉnh?**

### 10.1. Minh họa đơn giản

Giả sử cùng tập hợp có A bán cho B một lô hàng giá nội bộ **100 triệu đồng**, giá vốn tại A là **80 triệu đồng**; tại ngày cuối kỳ, B vẫn giữ toàn bộ lô hàng để sử dụng/bán ngoài trong tương lai. B và A đã ghi nhận giao dịch phù hợp với quy tắc của mỗi bên, công nợ song phương có thể đã **khớp 100 triệu**.

Để lập báo cáo hợp nhất theo chính sách và chuẩn mực tương ứng, doanh nghiệp phải xem xét:

- Loại trừ **doanh thu bán hàng nội bộ** và **giá vốn/chi phí nội bộ có liên quan**, theo phương pháp hợp nhất áp dụng.
- Loại trừ **công nợ nội bộ** giữa hai đơn vị nếu còn số dư tương ứng.
- Đánh giá phần **lãi nội bộ chưa thực hiện** trong hàng tồn kho cuối kỳ, với dữ kiện minh họa là **100 − 80 = 20 triệu đồng**, trong trường hợp toàn bộ hàng vẫn nằm trong nhóm và các giả định khác đáp ứng.

Nếu B đã bán một phần ra ngoài, việc tính lãi chưa thực hiện phải xét **phần hàng còn trong nhóm**. Thí dụ này là minh họa ý nghĩa nghiệp vụ, không phải hướng dẫn bút toán chuẩn cho mọi hệ thống kế toán.

**Hệ quả khi thiết kế ERP:** giữ được quan hệ hàng/dịch vụ nội bộ, pháp nhân, giá chuyển giao, giá vốn gốc, tồn kho còn lại, kỳ và tiền tệ. Chỉ số AR = AP không đủ để xác nhận các đầu ra phục vụ hợp nhất đã đúng.

### 10.2. Liên công ty với điều chuyển trong cùng pháp nhân

Với điều chuyển từ **kho X sang kho Y cùng công ty A**, có thể chỉ cần kiểm soát số lượng xuất, số lượng nhận, hàng đi đường và định giá theo chính sách; không mặc định sinh bán hàng nội bộ, AR/AP và bút toán loại trừ khi hợp nhất. Khi khảo sát As-Is/To-Be cần phân loại rõ **kho, chi nhánh, đơn vị lợi nhuận và pháp nhân**, tránh thiết kế nhầm giao dịch.

## 11. Tích hợp hai phía, gửi lại sự kiện và kiểm soát giao dịch trùng

Khi hai pháp nhân dùng ERP khác nhau, giao diện có thể nối PO–SO, phiếu xuất–nhận, hóa đơn, credit note và thanh toán. Khi cùng một ERP nhiều company code, chức năng tự động hóa nội bộ có thể sẵn nhưng vẫn cần kiểm soát trạng thái, quyền và lỗi định khoản.

### 11.1. Hợp đồng tích hợp phải xác định

- **Nguồn sự thật** của từng đối tượng: ai tạo PO, ai phê duyệt hóa đơn, ai quản lý giao nhận, ai quản lý mã đối tác.
- **Sự kiện kích hoạt:** phê duyệt PO, xác nhận SO, xuất hàng, nhận hàng, phát hành hóa đơn, ghi nhận điều chỉnh.
- **Khóa định danh:** công ty gửi/nhận, loại chứng từ, ID nguồn, dòng, phiên bản, mã thông điệp.
- **Quy tắc chống trùng (idempotency):** gửi lại cùng sự kiện không tự sinh SO/hóa đơn/bút toán thứ hai; thay đổi hợp lệ dùng phiên bản hoặc sự kiện điều chỉnh có kiểm soát.
- **Thứ tự và xử lý lỗi:** hóa đơn đến trước bản nhận hàng, credit note đến trước hóa đơn gốc, mạng gián đoạn, job bị chạy lặp.
- **Quyền và xác thực:** tài khoản dịch vụ có quyền tối thiểu, ghi log an toàn, không để dữ liệu một pháp nhân lộ cho người dùng pháp nhân khác.
- **Đối soát định kỳ:** tổng số bản tin và giá trị đã gửi, đã nhận, bị từ chối, đang chờ và ghi nhận thành công nghiệp vụ.

### 11.2. Thử nghiệm gửi trùng có thể tái hiện

**Dữ kiện giả định độc lập:** hệ thống B gửi PO-B-077 với mã thông điệp **MSG-IC-077**. A đã tạo SO-A-099 nhưng xác nhận về B bị timeout. B gửi lại chính thông điệp cũ.

**Kết quả đúng theo thiết kế mong muốn:** A chỉ có **một SO hợp lệ** tham chiếu PO-B-077; hệ thống có phản hồi hoặc log cho biết sự kiện đã xử lý, lưu mã/phiên bản, không tạo thêm doanh thu, hàng hoặc công nợ. Nếu lần gửi lại chứa **thay đổi thực sự**, phải qua quy trình sửa đổi được phê duyệt thay vì bỏ qua âm thầm hoặc nhân đôi chứng từ.

Một giao diện trả HTTP thành công chưa chắc giao dịch đã được ghi sổ hợp lệ; cần kiểm tra **kết quả nghiệp vụ phía đích** và khả năng truy vết sau khi job chạy.

## 12. Phân quyền và trách nhiệm phối hợp

Với quy trình liên pháp nhân, trách nhiệm không thể chỉ giao cho đội kỹ thuật. Cần chủ quy trình ở **hai bên**, kế toán ở **hai bên**, người quản trị đối chiếu chung và đầu mối hỗ trợ vận hành.

| Công việc / đầu ra | Chủ quy trình A | Chủ quy trình B | Kế toán và chủ dữ liệu hai bên | IT/tích hợp | PMO/chủ dự án |
| --- | --- | --- | --- | --- | --- |
| Thống nhất chính sách giao, nhận, trả hàng | R | **A** (chủ trì luồng mua trong ví dụ) | C | C | I |
| Xác định nghĩa vụ phát hành hóa đơn nội bộ đúng quy định | C | C | **A/R** (người được chỉ định phụ trách) | C | I |
| Phê duyệt ma trận mã đối ứng và tài khoản | C | C | **A/R** | R | I |
| Xây dựng giao diện và cơ chế chống trùng | C | C | C | **A/R** | I |
| Thực hiện kiểm nhận và xác nhận 4 cái từ chối | C | **A/R** | C | I | I |
| Đối chiếu AR/AP, phân tích chênh lệch cuối kỳ | C | C | **A/R** (đầu mối reconciliation được chỉ định) | R (báo cáo) | I |
| Phê duyệt xử lý thay đổi vượt phạm vi dự án | C | C | C | C | **A/R** (trong thẩm quyền) |
| Chấp nhận kết quả UAT quy trình liên đơn vị | R | R | R | C | **A** (theo điều lệ và chữ ký chuyên môn) |

Ma trận chỉ là **mô hình minh họa**, không thay quyền của từng pháp nhân; những dòng liên quan quyết định nghiệp vụ và ghi sổ phải có **người ký thực tế ở bên chịu trách nhiệm pháp lý**. Cột “Kế toán và chủ dữ liệu hai bên” phải được tách thành hai cá nhân/nhóm tương ứng trong ma trận dự án thật, cùng một **đầu mối tổng hợp** để xác nhận đối chiếu. Khi phân rã tới đầu ra nhỏ, đặt **một A rõ ràng cho mỗi đầu ra**, có đầy đủ chữ ký chuyên môn cần thiết.

### 12.1. Những quyền cần tách

Người tạo đơn, phê duyệt giá nội bộ, nhận hàng, xác nhận QC, lập hóa đơn, ghi nhận phải trả, sửa master data, giải phóng thanh toán và xử lý cấn trừ có thể tạo xung đột SoD nếu bị gom không kiểm soát. Cần thử:

1. Người dùng ở B có xem hoặc sửa được chứng từ thuộc A ngoài quyền đã cấp không?
2. Một nhân sự có thể vừa đổi tài khoản ngân hàng nội bộ vừa tự duyệt khoản thanh toán hay không?
3. Người nhập nhận hàng có được tự xóa lịch sử từ chối QC sau khi hóa đơn đã ghi sổ không?
4. Người chạy đối chiếu có thể tự phê duyệt ngoại lệ chênh lệch trọng yếu và tự đóng item không?
5. Tài khoản tích hợp có quyền rộng hơn nhu cầu thực tế hoặc không lưu được dấu vết khi sửa dữ liệu không?

Các quyền quản trị khẩn cấp phải có phạm vi, thời hạn, phê duyệt và log phù hợp. Không dùng user super-admin để chạy UAT rồi kết luận quyền giữa hai pháp nhân đã chính xác.

## 13. Quy trình đối chiếu và xử lý chênh lệch theo chu kỳ

### 13.1. Trước kỳ đối chiếu

1. **Chốt danh mục cặp đối ứng:** công ty A–B, hướng bán/mua, tài khoản, tiền tệ và chủ sở hữu từng cặp.
2. **Chốt lịch và snapshot:** thời điểm trích số liệu ở hai phía, trạng thái kỳ đã khóa/chưa khóa, phiên bản dữ liệu và người xuất.
3. **Kiểm tra master data:** mã đối tác, danh mục tài khoản, mã hóa đơn, ánh xạ chứng từ, tỷ giá và quyền truy cập.
4. **Dọn lỗi tích hợp đã biết:** bản tin bị từ chối, gửi trùng, thiếu chứng từ và hàng đợi chưa xử lý; không xóa log gốc.

### 13.2. Chạy đối chiếu

**Bước 1 – Đối chiếu số lượng chứng từ:** theo ID liên công ty và ID nguồn; phân biệt thiếu, trùng, đang chờ, chứng từ đảo và điều chỉnh.

**Bước 2 – Đối chiếu dòng giao nhận:** số lượng đặt, giao, thực nhận, chấp nhận, từ chối, trả, đơn vị tính, lô và trạng thái vận chuyển.

**Bước 3 – Đối chiếu hóa đơn:** hóa đơn gốc, credit note, điều chỉnh, mức thuế theo trường riêng, tiền tệ và ngày ghi sổ.

**Bước 4 – Đối chiếu AR/AP:** số dư mở từng hóa đơn và tổng theo cặp pháp nhân/kỳ/tiền tệ. Truy về dòng khi tổng khác hoặc tổng bằng nhau nhưng thiếu ghép chứng từ.

**Bước 5 – Đối chiếu thanh toán/cấn trừ:** chứng từ ngân hàng, đối ứng hóa đơn, tiền đang chuyển, khấu trừ, ngày giá trị và tỷ giá nếu có.

**Bước 6 – Lập danh sách chênh lệch:** phân nhóm nguyên nhân, phân cấp tác động, gán owner, hạn, hành động và người phê duyệt.

**Bước 7 – Sửa tại nguồn và chạy lại:** tạo credit note, bút toán điều chỉnh, đồng bộ lại chứng từ hoặc sửa mapping theo thẩm quyền; không sửa trực tiếp báo cáo đối chiếu rồi tuyên bố đạt.

**Bước 8 – Xác nhận hai phía:** kiểm chứng chứng từ đã sửa; mỗi pháp nhân có người có thẩm quyền xác nhận số của mình; báo cáo tổng hợp nêu còn ngoại lệ gì và điều kiện kết thúc.

### 13.3. Mẫu sổ theo dõi chênh lệch

| Trường | Ví dụ giả định |
| --- | --- |
| ID chênh lệch | REC-IC-014 |
| Cặp pháp nhân/hướng | A01 bán → B02 mua |
| Chứng từ | IC-102; INV-A-102; chứng từ AP tương ứng |
| Kỳ và tiền tệ | 12/2026; VND |
| AR – AP | 75.000.000 − 65.000.000 = **+10.000.000 đồng** |
| Nhóm nguyên nhân | Đang điều tra: credit note 10 triệu chỉ xuất hiện một phía |
| Owner / người xác nhận | Kế toán A và B, đầu mối đối chiếu được chỉ định |
| Bằng chứng | Hóa đơn gốc, credit note, log tích hợp, sổ chi tiết |
| Hành động | Xác định chứng từ hợp lệ, kỳ ghi nhận, cập nhật phía còn thiếu và chạy lại |
| Hạn / trạng thái | Trước mốc close theo lịch; Open → In Analysis → Corrected → Matched/Approved Exception |
| Chữ ký đóng | Người sở hữu công nợ hai phía theo quy chế |

Trạng thái **Approved Exception** cần ghi lý do, ngưỡng, người có thẩm quyền, hạn dự kiến xử lý và tác động báo cáo. Nó không đồng nghĩa chênh lệch đã về 0; số liệu vẫn phải được trình bày minh bạch.

### 13.4. Nhịp công việc tại thời điểm đóng kỳ

| Mốc tham khảo | Nội dung | Bên thực hiện |
| --- | --- | --- |
| **Trước kỳ close** | Rà soát hàng đi đường, đơn chưa nhận, hóa đơn/credit note dự kiến, lỗi tích hợp | Nghiệp vụ A/B, IT |
| **Ngày đóng giao dịch** | Chốt chứng từ hợp lệ, phân kỳ và thời điểm ghi sổ | Kế toán hai bên |
| **Chạy recon lần 1** | Xuất snapshot, ghép chứng từ, phát hiện thiếu/trùng/khác tiền tệ | Nhóm đối chiếu |
| **Xử lý ngoại lệ** | Truy chứng từ, phê duyệt sửa, chạy lại và ghi nhật ký | Owner theo nhóm nguyên nhân |
| **Xác nhận cuối kỳ** | Hai bên ký xác nhận số dư, danh sách timing/ngoại lệ còn mở | Kế toán/chủ dữ liệu được ủy quyền |
| **Dữ liệu phục vụ hợp nhất** | Chuyển bảng công nợ đã đối chiếu, doanh thu/chi phí nội bộ và dữ liệu lãi nội bộ theo yêu cầu | Nhóm kế toán hợp nhất |

Thời điểm và giới hạn ngày này phụ thuộc lịch close của doanh nghiệp. Một giao dịch đến sau snapshot cần được nhận diện bằng phiên bản/kỳ, không âm thầm chen vào bản báo cáo đã ký.

## 14. Triển khai quy trình trong ERP: các câu hỏi fit–gap phải giải được

Khi khảo sát và lựa chọn thiết kế, hỏi cả doanh nghiệp và đối tác:

| Quyết định thiết kế | Câu hỏi kiểm chứng | Bằng chứng cần có |
| --- | --- | --- |
| Mô hình công ty | ERP hỗ trợ nhiều legal entity trong một instance hay cần kết nối nhiều hệ thống? | Sơ đồ tổ chức, cấu hình company code, mô hình quyền |
| Đơn mua–đơn bán tự động | Khi B phê duyệt PO, A nhận SO như thế nào? Có cần phê duyệt bổ sung? | Luồng nghiệp vụ, mapping và log |
| Giao–nhận | Một lần giao nhiều lần nhận, hàng lỗi và trả hàng được theo dõi ra sao? | Trạng thái, phiếu giao/nhận, kiểm tra tồn |
| Định giá và thuế | Giá chuyển giao, đơn vị tính, mã thuế giữa pháp nhân khác gì? | Tài liệu chính sách được phê duyệt, cấu hình mẫu |
| Hóa đơn/điều chỉnh | Ai phát hành, khi nào ghi sổ, credit note đi sang B bằng cơ chế nào? | Bút toán minh họa, chứng từ, audit trail |
| AR/AP và tài khoản clearing | Cặp account nào được đối chiếu, báo cáo chi tiết nào hỗ trợ drill-down? | Báo cáo chi tiết theo cặp công ty/chứng từ |
| Tỷ giá và kỳ | So sánh theo transaction currency hay local currency? Xử lý kỳ khác thế nào? | Quy tắc kế toán, mẫu recon đa tiền tệ |
| Tích hợp | Chống trùng, retry, hàng đợi lỗi, thông báo thiếu chứng từ? | PoC hoặc thử SIT có mã sự kiện |
| Kiểm soát | Ai được thay đối tác/giá, sửa bút toán, cấn trừ công nợ? | Ma trận quyền, SoD, audit log |
| Hợp nhất | Có dữ liệu doanh thu, giá vốn, tồn cuối kỳ và đối tác nội bộ để loại trừ không? | Quy tắc mapping, báo cáo và quyền duyệt |

Khi một chức năng không có sẵn, ghi rõ **fit chuẩn, fit bằng cấu hình, gap cần tùy biến, gap cần tích hợp hay workaround**; đánh giá chi phí vòng đời, rủi ro nâng cấp, vận hành và kiểm thử. Không chấm “đã đáp ứng” vì nhà cung cấp hứa có thể phát triển.

## 15. Kịch bản SIT/UAT liên phòng ban

**SIT** kiểm tra tính tích hợp dữ liệu và kỹ thuật; **UAT** kiểm tra người dùng, chủ quy trình và kế toán có thực hiện đúng nghiệp vụ theo tiêu chí được duyệt hay không. Với quy trình liên đơn vị, phải có **người kiểm ở A và B**, không chỉ một đội dự án trung tâm tự thực hiện mọi vai trò.

### 15.1. Bộ ca kiểm thử tối thiểu

| ID | Kịch bản | Bằng chứng kỳ vọng |
| --- | --- | --- |
| IC-T01 | PO B tạo SO A, giao–nhận đủ, hóa đơn đúng và thanh toán | ID ghép xuyên hai phía, đúng số lượng/giá trị, AR/AP khớp |
| IC-T02 | A giao 100, B chấp nhận 96, từ chối 4; phát hành credit note hợp lệ | Số lượng kho, chứng từ điều chỉnh, AR/AP ròng và log QC đúng |
| IC-T03 | Giao một lần, nhận nhiều lần; hóa đơn đến trước GR | Không ghi nhận trùng hoặc mở thanh toán sai; trạng thái chờ được giám sát |
| IC-T04 | A xuất 31/12, B nhận 02/01 | Cut-off và hàng đi đường theo chính sách; item chênh có chứng cứ |
| IC-T05 | Giao dịch USD khi công ty dùng tiền tệ chức năng khác nhau | Đối chiếu tiền giao dịch; tỷ giá và đánh giá lại có giải thích |
| IC-T06 | Gửi lại cùng event sau timeout | Không tạo hai SO/hóa đơn/bút toán; có log và cách truy vết |
| IC-T07 | Thông điệp sai mã hàng hoặc đối tác | Bị từ chối đúng, vào hàng đợi lỗi và xử lý lại sau sửa |
| IC-T08 | Người dùng B thử sửa chứng từ A; người lập tự duyệt | Ngăn hoặc kiểm soát đúng quyền, lưu log và bằng chứng |
| IC-T09 | Credit note ở A nhưng B chưa ghi sổ | Báo chênh chi tiết; không tự ép số; luồng xử lý có owner |
| IC-T10 | Cấn trừ hai chiều công nợ có chứng từ phê duyệt | Hai bên có căn cứ, không cấn trừ tự động sai pháp nhân |
| IC-T11 | Bán nội bộ tạo lãi chưa thực hiện trong tồn cuối kỳ | Báo cáo có đủ dữ liệu phục vụ quy trình hợp nhất |
| IC-T12 | Chuyển đổi các số dư AR/AP nội bộ từ hệ thống cũ | Tổng và chi tiết theo cặp/đơn/currency đúng; không thiếu/trùng |

### 15.2. Tiêu chí đạt không chỉ là “test case xanh”

Mỗi ca cần có: tiền điều kiện, snapshot dữ liệu, các vai trò thực hiện, thứ tự, dữ kiện cụ thể, kết quả kỳ vọng **ở cả hai công ty**, bằng chứng sổ cái và log, người xác nhận, mã lỗi và kết quả chạy lại. Với IC-T02, không đủ chứng minh 96 cái trong kho B; còn phải xác định 4 cái bị từ chối, 8 triệu chênh ban đầu, chứng từ điều chỉnh và kết quả AR/AP.

**Không dùng test user quản trị** để bỏ qua phân quyền hoặc sửa trực tiếp dữ liệu thử làm bằng chứng quy trình đạt. Đối với lỗi kiểm soát trọng yếu hoặc số dư tài chính chưa đối soát, cần tiêu chí Go/No-Go rõ thay vì chỉ tính tỷ lệ phần trăm test case pass.

## 16. Di chuyển dữ liệu và chuyển đổi hệ thống

Một chương trình ERP có thể có hàng nghìn khoản phải thu/phải trả nội bộ tồn từ hệ thống cũ. Việc chỉ nạp tổng số dư mà không giữ chi tiết hóa đơn gốc sẽ làm khó đối chiếu, thanh toán và loại trừ hợp nhất.

### 16.1. Dữ liệu chuyển đổi cần gì?

- Danh sách **cặp pháp nhân/đối tác** và bản đồ mã nguồn–đích.
- Chứng từ chưa tất toán: hóa đơn, credit note, thanh toán trước, khoản đang tranh chấp, clearing.
- Số dư theo **chứng từ, bên đối ứng, tiền tệ giao dịch, kỳ và ngày đến hạn**; thông tin tỷ giá, nếu cần.
- Hàng đang vận chuyển, hàng đã giao chưa nhận, đơn còn mở và các chứng từ trả hàng.
- Các item recon chưa xử lý từ hệ thống cũ, nguyên nhân, người xử lý và hạn dự kiến.
- Lịch sử tham chiếu đủ để đối chiếu khoản thanh toán sau Go-live với chứng từ trước Go-live.

### 16.2. Đối soát ba lớp khi nạp dữ liệu

**Lớp 1 – Khối lượng:** số đối tác, số chứng từ, số dòng, số khoản thanh toán, số bản ghi bị từ chối hoặc trùng.

**Lớp 2 – Giá trị:** tổng số dư mở theo từng pháp nhân, cặp đối ứng, tài khoản, tiền tệ; phân biệt số gốc và số quy đổi. Đối chiếu trước và sau nạp.

**Lớp 3 – Quan hệ:** khoản AR ở A ghép được với AP tương ứng ở B; credit note và thanh toán còn dẫn đến hóa đơn gốc; item đang tranh chấp còn lịch sử.

**Ví dụ độc lập:** hệ thống cũ có **45 khoản công nợ nội bộ còn mở** của cặp A→B, tổng **900.000.000 đồng**; ERP mới có **44 khoản**, tổng **882.000.000 đồng**. Lệch **1 khoản và 18.000.000 đồng**. Cần xác định khoản thiếu, nguyên nhân, xử lý nạp lại không tạo trùng và đối chiếu song phương; không chấp nhận chỉ báo “98% bản ghi đã thành công”.

### 16.3. Cutover và điều kiện đưa vào vận hành

Trước Go-live cần diễn tập:

1. Chốt **khoảng dừng giao dịch** và xử lý các đơn xuất/nhận đang dở, hàng đi đường và hóa đơn chờ ghi.
2. Đóng băng dữ liệu nguồn theo thời điểm đã duyệt, xuất snapshot với checksum/đếm bản ghi phù hợp.
3. Nạp danh mục và số dư theo đúng thứ tự phụ thuộc; báo cáo các bản ghi bị từ chối.
4. So sánh từng sổ A/B với hệ thống cũ, rồi **đối chiếu chéo A với B** tại thời điểm chuyển đổi.
5. Thử tạo một giao dịch liên đơn vị mới, một giao dịch điều chỉnh và một giao dịch lỗi tích hợp.
6. Kiểm chứng phân quyền, tài khoản tích hợp, cảnh báo và trách nhiệm theo ca trực.
7. Lập hồ sơ Go/No-Go có đầy đủ chữ ký của **chủ dữ liệu hai bên**, CNTT/tích hợp và chủ dự án/cấp quyết định theo thẩm quyền.

Nếu lệch trọng yếu chưa giải thích, không tự coi số dư “đã đạt” do dự án đến hạn; phải có phương án xử lý và quyết định rủi ro hợp lệ. Sau Go-live, hypercare cần theo dõi số giao dịch liên đơn vị thật, hàng đi đường, bản tin trùng và tỷ lệ đối chiếu thành công theo chu kỳ.

## 17. KPI vận hành và hồ sơ bàn giao

### 17.1. Chỉ số hữu ích

| Chỉ số | Cách tính/quan sát | Điều cần cảnh giác |
| --- | --- | --- |
| **Tỷ lệ ghép chứng từ** | Số chứng từ trong phạm vi có đối ứng đúng / tổng chứng từ hợp lệ | Tổng tiền khớp vẫn có thể có chứng từ thiếu/trùng |
| **Tỷ lệ recon khớp** | Số cặp/chứng từ đạt tiêu chí / tổng trong kỳ | Định nghĩa rõ ngoại lệ chờ được duyệt và chưa giải thích |
| **Giá trị lệch chưa giải thích** | Tổng trị tuyệt đối chênh chưa có nguyên nhân/giải pháp hợp lệ, theo tiền tệ | Không cộng VND và USD trực tiếp; tách theo loại |
| **Tuổi item chênh** | Ngày kể từ phát hiện hoặc quá hạn, phân theo mức rủi ro | Lệch cũ có thể bị “làm mới” khi chạy lại báo cáo |
| **Thời gian PO–SO / xuất–nhận** | Từ sự kiện nguồn đến đối ứng ghi nhận | Cần xử lý các đợt giao nhiều lần và hàng đi đường |
| **Thông điệp lỗi/trùng** | Số message từ chối, retry, tạo trùng bị chặn | API thành công không đồng nghĩa chứng từ đúng |
| **Tồn đọng close kỳ** | Số item chưa xử lý trước khi chốt và giá trị liên quan | Phải có owner, deadline và người duyệt ngoại lệ |
| **Sai lệch migration** | Số lượng và giá trị nguồn–đích theo cặp/currency | Nạp 100% kỹ thuật chưa chứng minh đối ứng đúng |

Khi báo cáo kết quả, ghi **kỳ, snapshot, loại tiền, mẫu số, tiêu chí loại trừ, người sở hữu và liên kết chứng từ**. Đối với lệch trọng yếu, cần báo cả số dư tuyệt đối và nguồn gốc; số trung bình có thể che khuất vài giao dịch lớn.

### 17.2. Hiện vật bàn giao tối thiểu

- Sơ đồ As-Is/To-Be của từng loại giao dịch liên pháp nhân và nội bộ cùng pháp nhân.
- Danh sách công ty, cặp đối tác, dữ liệu master, chart of accounts, tài khoản clearing và quy tắc tiền tệ/kỳ.
- Tài liệu chính sách giao/nhận, hóa đơn, trả hàng, credit note, thanh toán/cấn trừ và điều chỉnh.
- Bảng ánh xạ trạng thái, mã ID liên công ty, trường tích hợp, phương án retry/idempotency và xử lý lỗi.
- RACI, ma trận phân quyền, lịch close, quy trình đối chiếu và danh sách người ký mỗi phía.
- Bộ test case SIT/UAT, kết quả và bằng chứng, item lỗi còn mở cùng hạn xử lý.
- Báo cáo migration theo số lượng/giá trị/quan hệ, biên bản đối soát số dư hai bên.
- Runbook hỗ trợ vận hành, dashboard cảnh báo, danh sách ticket, đầu mối hỗ trợ sau Go-live.

## 18. Bài tập thực hành: tìm nguyên nhân thay vì ép số liệu

### 18.1. Đề bài

Hai công ty **X** và **Y** cùng tập đoàn, X là bên bán và Y là bên mua. Giao dịch mẫu **IC-EX-01** trong kỳ 12/2026 có thông tin độc lập với các ví dụ trước:

| Dữ kiện | Giá trị |
| --- | --- |
| Đơn mua nội bộ | 50 cái, đơn giá **3.000.000 đồng/cái**, trước thuế |
| Số lượng X xuất | 50 cái |
| Số lượng Y chấp nhận | 48 cái; 2 cái từ chối do hỏng |
| Hóa đơn ban đầu do X phát hành | 50 × 3.000.000 = **150.000.000 đồng** |
| Phải thu X đang báo cáo cuối kỳ | **150.000.000 đồng** |
| Phải trả Y đang báo cáo cuối kỳ | **144.000.000 đồng** |
| Chứng từ đã biết | Y cho biết có chứng từ điều chỉnh trị giá 6.000.000 đồng; X chưa tìm được bản đã ghi sổ |
| Thanh toán | Chưa phát sinh, tất cả giá trị trước thuế |

Yêu cầu:

1. Tính số lượng, giá trị được chấp nhận và chênh lệch AR/AP.
2. Liệt kê ít nhất **ba khả năng** gây ra chênh lệch mà chưa kết luận vội phía nào sai.
3. Thiết kế chuỗi truy vết cần kiểm tra: PO/SO, DN/GR/QC, hóa đơn, credit note, bút toán, log giao diện.
4. Đề xuất người phụ trách mỗi bước và điều kiện để chuyển item từ **Variance** sang **Matched**.
5. Nếu X đã khóa kỳ nhưng Y ghi credit note trong tháng 12, nên làm gì trước khi quyết định điều chỉnh?
6. Chỉ rõ vì sao việc hai số dư về bằng nhau vẫn chưa đủ để kết luận **2 cái hàng hỏng đã được giải quyết**.

### 18.2. Gợi ý tự đối chiếu

- Y chấp nhận **48 cái**, tương ứng **144.000.000 đồng**; 2 cái bị từ chối có giá trị theo giá giao dịch **6.000.000 đồng**. Chênh lệch AR X − AP Y = **+6.000.000 đồng**.
- Có thể Y đã ghi credit note hợp lệ mà X chưa đồng bộ; hai bên ghi nhận điều chỉnh khác kỳ; một phía dùng bút toán tạm chờ xử lý; Y nhập sai; hoặc số ghi nhận chưa cùng tập chứng từ. Chứng từ điều chỉnh được Y nói tới **chưa chứng minh** X phải giảm AR ngay.
- Chủ quy trình kho/QC hai bên kiểm số lượng và tình trạng hàng; kế toán X/Y xác minh hóa đơn, credit note, kỳ ghi sổ và chính sách; IT kiểm tra log/khóa ghép; PMO hoặc đầu mối recon quản lý item và hạn xử lý.
- Nếu credit note **được xác nhận hợp lệ và ghi nhận đầy đủ ở cả hai bên** theo kỳ phù hợp, AR và AP đối ứng của giao dịch có thể cùng về **144 triệu đồng** trước thanh toán. Để đánh dấu Matched cần đối chiếu đúng ID, trạng thái, tiền tệ và chứng từ, có xác nhận hai phía.
- Khi kỳ đã khóa, phải hỏi kế toán hai bên về ngày phát sinh, quy tắc cut-off, khả năng ghi điều chỉnh đúng kỳ và thẩm quyền; có thể cần giải thích timing item đến kỳ sau, chứ không tự sửa ngày để số đẹp.
- Hai cái hàng hỏng vẫn cần **chứng từ trả hàng/xử lý QC, quyền sở hữu và ảnh hưởng kho** phù hợp. Công nợ đã khớp không thay thế hồ sơ giải quyết hàng vật lý.

## 19. Checklist áp dụng cho dự án ERP

- [ ] Đã phân biệt giao dịch giữa hai pháp nhân với điều chuyển trong cùng pháp nhân.
- [ ] Có owner nghiệp vụ và kế toán ở **mỗi** phía, cùng đầu mối đối chiếu và người ký chốt kỳ.
- [ ] Quy định đối tác nội bộ, mã hàng, đơn vị tính, tiền tệ, tài khoản, điều khoản và thuế đã được phê duyệt.
- [ ] PO–SO, giao–nhận, hóa đơn, credit note, AR/AP, thanh toán và điều chỉnh có mã tham chiếu xuyên suốt.
- [ ] Hàng đi đường, hàng lỗi, nhận một phần, trả hàng và lệch kỳ có trạng thái và quy trình xử lý.
- [ ] Quy tắc so sánh đã chốt cùng cặp pháp nhân, kỳ, loại giá trị, tiền tệ, snapshot và chuẩn hóa dấu.
- [ ] Đối chiếu cả **chứng từ, dòng nghiệp vụ, số lượng, tiền và số dư**; không chỉ đối chiếu tổng.
- [ ] Mỗi chênh lệch có ID, nguyên nhân, owner, hạn, bằng chứng, người duyệt ngoại lệ và trạng thái.
- [ ] Không dùng bút toán điều chỉnh hoặc loại trừ hợp nhất để che chênh lệch chưa giải thích.
- [ ] Tích hợp có idempotency, retry, cảnh báo và cơ chế đối soát nguồn–đích.
- [ ] Phân quyền theo pháp nhân, kiểm soát SoD và nhật ký thay đổi đã được SIT/UAT thực chứng.
- [ ] Migration kiểm số lượng, giá trị và khả năng ghép AR/AP của các khoản còn mở.
- [ ] Có cổng Go/No-Go cho dữ liệu nội bộ trọng yếu, lịch close và người chấp nhận rủi ro.
- [ ] Đội vận hành nhận runbook, dashboard, quyền truy cập, danh mục item tồn và cam kết hỗ trợ.

**Nguyên tắc cần nhớ:** giao dịch liên đơn vị thành công khi **cả hai phía đều nhìn thấy cùng một sự kiện, ghi nhận đúng trách nhiệm và thời điểm của mình, giải thích được mọi chênh lệch trọng yếu và cùng xác nhận bằng chứng**. Đối chiếu AR/AP là một bước quan trọng, nhưng phải đi cùng đối chiếu giao–nhận, hóa đơn, dữ liệu, quyền và trạng thái. Thiết kế luồng xuyên suốt từ đầu giúp ERP chuyển từ hai bộ chứng từ rời rạc thành một quy trình có thể kiểm soát, nghiệm thu và vận hành bền vững.
