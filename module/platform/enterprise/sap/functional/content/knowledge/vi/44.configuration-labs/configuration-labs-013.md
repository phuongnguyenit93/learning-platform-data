# Nghiệm thu nhà máy từ lệnh sản xuất qua kiểm tra chất lượng đến quyết toán giá thành và tồn cuối

## 1. Kết quả cần chứng minh

Một lệnh sản xuất không được nghiệm thu chỉ vì màn hình báo đã hoàn tất. Bằng chứng phải nối được bốn lớp:

1. **Sản xuất:** đúng phiên bản vật tư, đủ sản lượng và không xác nhận làm lại hai lần.
2. **Chất lượng:** phân biệt hàng đạt, hàng chờ làm lại và hàng loại; không biến hàng chờ kiểm thành hàng được phép xuất.
3. **Kho:** truy được lô nguyên liệu đến lô thành phẩm, lượng nhập và lượng xuất.
4. **Giá thành:** chi phí phát sinh, giá nhập kho, chênh lệch và chứng từ settlement giải thích được cho nhau.

Bài thực hành dùng tình huống **NM-06**, nhà máy **NM01**, tháng **06/2026**, giờ Việt Nam. Đây là dữ liệu giả lập để thiết kế và thực hiện nghiệm thu trên hệ thống thử, không phải bằng chứng một hệ thống SAP thực tế đã chạy đạt. Bỏ qua thuế.

Sau bài học, người học phải lập được hồ sơ trả lời: **100 bộ đã xử lý đi đâu, 206 vòng đã dùng vào đâu, 7.650.000 đồng được đối chiếu thế nào, và vì sao cuối ca chỉ còn 65 bộ thành phẩm?**

## 2. Chốt phạm vi và cách cấu hình bài thử

### 2.1. Ca chính và những nhánh không được cộng chung

Ca nghiệm thu chính là **MO-06**, từ phát hành ngày 14/06 đến trạng thái sau nhập thành phẩm và xuất **PX-06** ngày 17/06, kèm phép thử quyết toán chênh lệch của chính lệnh.

Không cộng vào ca chính:

- Lệnh **MO-07**, chỉ dùng đối chứng phiên bản BOM trên bản sao.
- Mẻ phối trộn **ME-20**, vì có đồng sản phẩm, phụ phẩm và cách phân bổ khác.
- Lệnh bảo trì **PM-22**, có khoản quyết toán 700.000 đồng về **CC-01** riêng.
- Tình huống bán theo đơn **SO-M6**, kiểm tra đầu vào **IQ-06** và nhánh thu hồi từ khách hàng.
- Số liệu tốc độ tác vụ kho, vì không phải sản lượng mới của nhà máy.

Nếu mở một nhánh sai lệch, phải khôi phục bản sao về mốc đã ghi trước khi thử nhánh kế tiếp. Không sửa trực tiếp số dư cuối để làm báo cáo khớp.

### 2.2. Ghi lại hệ thống thử trước khi bắt đầu

Phiếu thiết lập cần có phiên bản và edition SAP, client, nhà máy, khu vực định giá, kỳ ghi sổ, đơn vị tiền tệ, kiểu lệnh, cách định giá thành phẩm và người phụ trách từng bước.

Chọn một quy trình khả dụng của hệ thống thử, rồi giữ nhất quán:

| Quyết định | Điều phải ghi rõ |
|---|---|
| Cách tập hợp chi phí | MO-06 là đối tượng được theo dõi; báo cáo nào chứng minh chi phí của nó |
| Định giá nhập thành phẩm | Giá tiêu chuẩn mẫu 75.000 đồng/bộ; không tự đổi sang giá thực tế bình quân |
| Cấp phát vật tư | Thủ công hay backflush; cách ngăn cùng phiếu bị ghi hai lần |
| Kiểm tra chất lượng | Kiểm tra trong sản xuất, tại nhập kho, hay biến thể được cấu hình cụ thể |
| Xác nhận và nhập kho | Nhập kho riêng hay được tạo tự động từ xác nhận; chỉ một đường ghi nhận cho cùng sản lượng |
| Xử lý chi phí cuối lệnh | Theo sự kiện hay theo quy trình đóng kỳ mà hệ thống hỗ trợ |
| Đối tượng nhận chênh lệch | Mã thực tế đã được phê duyệt trong hệ thống thử và bằng chứng quy tắc settlement |

Không giả định mọi SAP S/4HANA đều có cùng ứng dụng, giao dịch hoặc chuỗi đóng kỳ. Tài liệu SAP phân biệt việc ghi nhận WIP, chênh lệch và settlement theo cách xử lý đã cấu hình. Đối với bài này, điều kiện nghiệm thu là kết quả kinh tế và dấu vết chứng từ, không phải buộc mọi edition chạy cùng một nút bấm. [SAP: Product Cost by Order](https://help.sap.com/docs/r/4032610758dc437089f0c28320eec93f/latest/en-US/01500bf05468400b873c792b38c44161.html).

### 2.3. Phân công và quyền quyết định

- **PP:** xác nhận nội dung lệnh, BOM và sản lượng.
- **Kho/MM:** chứng minh cấp phát, nhập kho, xuất kho và tồn theo lô.
- **QM:** ghi kết quả, quyết định xử lý hàng đạt, làm lại và loại.
- **CO/FI:** kiểm tra giá trị, chênh lệch, quy tắc và kết quả settlement.
- **Điều phối tích hợp:** đối chiếu thông điệp MES với giao dịch đã ghi.
- **Người nghiệm thu:** kiểm tra bằng chứng chéo, không chỉ dựa vào xác nhận miệng của người nhập liệu.

Quyền sửa BOM sau phát hành, phê duyệt ngoại lệ, quyết định chất lượng và quyết toán phải được kiểm tra theo vai trò. Không dùng tài khoản có toàn quyền để che việc thiếu kiểm soát của vai trò nghiệp vụ.

## 3. Bộ dữ kiện để tự thực hiện

### 3.1. Lệnh, phiên bản và tồn đầu

**MO-06** phát hành ngày **14/06** cho **100 bộ V6**:

- BOM **B1** có hiệu lực đến hết 14/06: mỗi bộ dùng một thân và hai vòng **G1**.
- BOM **B2** có hiệu lực từ 15/06: mỗi bộ dùng một thân và hai vòng **G2**, áp dụng cho lệnh mới.
- MO-06 giữ B1 theo phê duyệt **EC-06**, ký ngày 13/06.
- Tồn đầu có **105 thân** và **220 vòng G1**.
- Giá một thân là **50.000 đồng**; một vòng G1 là **5.000 đồng**.
- Không có giao dịch vật tư nào khác trong ca chính.

Trên bản sao riêng, **MO-07** phát hành ngày 15/06 cho 10 bộ mới dùng B2, cần 10 thân và 20 vòng G2. MO-07 không lấy vật tư từ kho ca chính MO-06.

### 3.2. Nhật ký sản xuất và chất lượng

| Ngày | Dữ kiện đã cho |
|---|---|
| 14/06 | Cấp 100 thân và 200 vòng G1 lô G-14. Phát sinh 1.000.000 đồng nhân công và 500.000 đồng chi phí chung. |
| 15/06 | Có 90 bộ đạt, 6 bộ chờ làm lại, 4 bộ loại. Cả 100 bộ đã qua công đoạn lắp ráp. |
| 16/06 | Cấp thêm 6 vòng G1 lô G-16 để thay 6 vòng cũ; mỗi bộ làm lại thay một vòng. Công làm lại là 120.000 đồng. |
| 17/06 | Tái kiểm: 5 bộ đạt, 1 bộ loại. Nhập kho toàn bộ 95 bộ tốt. Xuất 30 bộ thuộc nhóm đạt lần đầu cho KH-06 theo PX-06. |

Để truy xuất, dùng **TP-14** cho 90 bộ đạt lần đầu và **TP-16** cho 5 bộ đạt sau làm lại. Đây là hai nhóm thành phẩm cần giữ được dấu vết khác nhau, dù tổng nhập kho cùng bằng 95 bộ.

Tại mốc 15/06, theo dõi riêng:

- 90 bộ đã hoàn tất nhưng còn chờ nhập kho.
- 6 bộ còn dở dang.
- 4 bộ loại.

Phép tính giản lược của bài định giá phần 6 bộ dở dang theo vật tư đã cấp, mỗi bộ 60.000 đồng. Đây là **giả định đối chiếu của bài tập**, không phải công thức WIP mặc định trong SAP và không phải khoản chi phí được cộng thêm vào lệnh.

### 3.3. Dữ kiện tích hợp MES

Xác nhận làm lại **CF-16** của MO-06 có:

| Loại thời điểm | Giá trị |
|---|---|
| MES ghi nhận sự kiện | 16/06 lúc 14:00 |
| ERP nhận lần đầu | 16/06 lúc 14:20 |
| ERP nhận bản gửi lại | 16/06 lúc 14:25 |

Nội dung kinh tế chỉ có **một** lần làm lại 6 bộ, thay 6 vòng và phát sinh 120.000 đồng công. Phiếu cấp thêm 6 vòng đã được ghi riêng. Nhận CF-16 không được tạo thêm một lần xuất 6 vòng.

Sáu bộ sau làm lại còn chờ tái kiểm tới ngày 17/06. Nhận thông điệp không tự chứng minh chúng đã thành thành phẩm đạt chất lượng.

### 3.4. Kho, giá nhập và quyết toán mẫu

- Giá nhập tiêu chuẩn: **75.000 đồng/bộ tốt**.
- Chênh lệch trước settlement chưa được phân bổ vào giá vốn.
- Trong phép thử quyết toán, chuyển **đủ chênh lệch** của MO-06 sang đối tượng nhận đã duyệt để số dư lệnh về 0.
- Không lấy CC-01 của PM-22 làm đối tượng nhận cho MO-06 khi không có phê duyệt phù hợp.

Nhật ký kho ngày 17/06:

| Tác vụ | Bắt đầu | Kết thúc/xác nhận | Số lượng |
|---|---|---|---:|
| IN-06 | 08:00 | 08:30 | Nhập 95 bộ |
| PK-06 | 09:00 | 09:15 | Lấy 30 bộ cho PX-06 |
| GI-06 | 09:20 | 09:30 | Xuất 30 bộ |
| PK-06 gửi lại | — | 09:16 | Cùng tác vụ đã xác nhận |

Mốc giờ ghi trên log cần phân biệt thời gian nghiệp vụ với thời gian hệ thống tiếp nhận. Không đổi ngày sản xuất để khớp thời điểm nhận bản gửi lại.

## 4. Thiết kế chuỗi bằng chứng

Sử dụng một bảng liên kết để mỗi số trên báo cáo có thể truy ngược về chứng từ:

```text
EC-06 → MO-06 giữ B1
           │
           ├─ Cấp 100 thân + 200 G1/G-14
           ├─ Xác nhận lắp ráp → 90 đạt, 6 chờ làm lại, 4 loại
           ├─ Phiếu cấp 6 G1/G-16
           ├─ CF-16 → công làm lại, xử lý bản lặp
           ├─ Tái kiểm → 5 đạt, 1 loại
           │
           └─ Nhập 95 bộ
                ├─ TP-14: 90 → PX-06: 30 → còn 60
                └─ TP-16:  5 → chưa xuất   → còn  5
           
Chi phí MO-06 → giá trị nhập kho → chênh lệch
                                    │
                                    └─ settlement đã duyệt → số dư lệnh
```

Trong bảng bằng chứng, lưu tối thiểu: số chứng từ, dòng chứng từ, vật tư hoặc đối tượng, lô, số lượng, đơn vị, giá trị, ngày nghiệp vụ, ngày ghi sổ, thời điểm hệ thống và người thực hiện.

Ảnh chụp chỉ có một tổng số không thay thế được danh sách chứng từ. Nếu báo cáo tự tổng hợp theo tháng, phải chứng minh bộ lọc chỉ lấy MO-06 và đúng phạm vi NM01.

## 5. Các cổng nghiệm thu trên hệ thống thử

### Cổng A — Lệnh giữ đúng phiên bản

1. Mở nội dung lệnh MO-06 và lưu bằng chứng thành phần vật tư đã được chọn.
2. Đối chiếu ngày phát hành 14/06, B1 và phê duyệt EC-06.
3. Sau mốc hiệu lực B2, kiểm tra MO-06 vẫn dùng G1 đúng ngoại lệ.
4. Trên bản sao độc lập, kiểm tra MO-07 dùng B2 và G2.
5. Xác nhận không có chứng từ MO-07 đi vào báo cáo ca chính.

**Điều kiện đạt:** giải thích được đồng thời hai lệnh dùng hai phiên bản mà không đổi lịch sử MO-06. Chỉ cho thấy bản master BOM mới nhất là chưa đủ.

### Cổng B — Vật tư và chi phí được ghi đúng một lần

1. Đối chiếu phiếu cấp 100 thân và 200 vòng G-14 vào đúng MO-06.
2. Kiểm tra ghi nhận 1.000.000 đồng công và 500.000 đồng chi phí chung.
3. Đối chiếu phiếu cấp bổ sung 6 vòng G-16.
4. Xác nhận cơ chế thủ công/backflush không ghi lại cùng lượng đã cấp.
5. Liên kết chi phí công làm lại với CF-16 nhưng không ghi thêm vật tư từ chính thông điệp đó.

SAP mô tả xuất vật tư cho lệnh là nghiệp vụ làm giảm tồn và đưa chi phí vật tư vào đối tượng sản xuất; xác nhận hoạt động có thể tác động đến chi phí và hàng hóa tùy cấu hình. Vì vậy phải rà các nghiệp vụ tự động đi kèm, không chỉ màn hình nhập chính. [SAP: Processing Production Orders](https://learning.sap.com/courses/exploring-end-to-end-business-processes-in-sap/production-order-processing_b61dc067-bab8-461e-aa8a-2331d7d04bf4).

**Điều kiện đạt:** một dấu vết kinh tế cho mỗi lần cấp phát/hoạt động, không có cùng lượng xuất vừa được ghi thủ công vừa được backflush.

### Cổng C — Chất lượng và sản lượng không bị cộng trùng

1. Ghi nhận phân loại 90 đạt, 6 chờ làm lại và 4 loại ở mốc 15/06.
2. Lưu dấu vết việc xử lý đúng nhóm 6 bộ, không mở một đợt sản xuất mới 6 bộ ngoài 100 bộ gốc.
3. Ghi tái kiểm ngày 17/06: 5 đạt, 1 loại.
4. Đối chiếu nguồn gốc TP-14 và TP-16.
5. Kiểm tra hàng chờ làm lại chưa được tính vào hàng tốt có thể xuất.

**Chọn biến thể QM rõ ràng.** Nếu kiểm tra là công đoạn cuối của lệnh, phải lưu kết quả và xử lý lô kiểm phù hợp quy trình đó. Nếu dùng kiểm tra tại nhập kho với loại kiểm tra có liên quan tồn, chứng minh hàng ở loại tồn nào trước và sau quyết định sử dụng. Hai biến thể không có cùng cách tạo và liên kết inspection lot; không mặc định một production order luôn chỉ có một inspection lot. [SAP: Processing of Inspection Lots for the Goods Receipt for the Production Order](https://learning.sap.com/courses/performing-quality-management-in-production/processing-of-inspection-lots-for-the-goods-receipt-for-the-production-order_df917051-61e8-48a4-b0c9-9e5eb5678406).

Bài đã cho quyết định đạt vào 15/06 và sau tái kiểm 17/06; không tự thêm giao dịch nhập kho sớm cho 90 bộ chỉ để thuận một màn hình mẫu. Nếu hệ thống thử cần xử lý kiểm tra tại nhập kho, mô tả đầy đủ chuỗi ngày 17/06 và bằng chứng chất lượng cần thiết trước khi PX-06 xuất hàng.

**Điều kiện đạt:** 95 bộ tốt, 5 bộ loại, không còn 6 bộ dở dang được treo đồng thời sau kết thúc. Chứng từ xác nhận và dữ liệu chất lượng có thể thể hiện rework riêng, nhưng báo cáo sản lượng cuối không được cộng 100 + 6 thành 106 bộ đầu ra.

### Cổng D — Thông điệp chậm và bản lặp không tạo giao dịch mới

Đối chiếu ba thời điểm của CF-16 với bảng ghi nhận thực tế trên ERP:

- Bản nhận lúc 14:20 liên kết đến cùng lần làm lại được MES ghi lúc 14:00.
- Bản nhận lúc 14:25 có cùng tham chiếu nghiệp vụ; hệ thống nhận diện đã xử lý.
- Tổng công làm lại, vật tư bổ sung và lượng chờ tái kiểm không tăng sau bản lặp.
- Nếu một phần xử lý từng lỗi, kiểm tra trạng thái từng phần và chứng từ đã có trước khi chạy lại. Không coi mọi trạng thái lỗi giao diện là “chưa ghi gì”.

Không bịa tên trường hay cơ chế chống trùng có sẵn trong mọi hệ thống SAP. Trong hồ sơ thử, mô tả khóa đối chiếu thực tế của tích hợp, ví dụ kết hợp hệ thống nguồn, MO-06 và CF-16, cùng quy tắc nhận diện phiên bản hoặc lần đảo hợp lệ.

**Điều kiện đạt:** có log nhận hai lần nhưng chỉ một kết quả kinh tế. “Đã nhận thông điệp thành công” không thay thế đối chiếu chứng từ.

### Cổng E — Nhập, lấy và xuất kho giữ nguyên dấu vết lô

1. Đối chiếu IN-06 nhập 95 bộ với TP-14 và TP-16.
2. Đối chiếu PK-06 lấy 30 bộ từ nhóm TP-14.
3. Gửi lại cùng xác nhận PK-06 theo kịch bản thử được cho phép.
4. Kiểm tra bản lặp không tạo lượng lấy thêm, dòng xuất thêm hoặc tác vụ độc lập.
5. Đối chiếu GI-06 và PX-06 chỉ xuất 30 bộ.
6. So tồn tổng, tồn theo lô, loại tồn và danh sách chứng từ.

**Điều kiện đạt:** 65 bộ còn trong kho, gồm 60 TP-14 và 5 TP-16. Tồn vật lý, tồn sổ và lượng khả dụng phải được đọc theo đúng loại tồn. Một tổng 65 có thể che việc xuất nhầm 5 TP-16.

Tác vụ lấy và xuất có thể cùng liên quan 30 bộ nhưng không phải hai lần giảm tồn vật lý độc lập của ca chính. Người thử phải xác định rõ loại số liệu từng báo cáo đang thể hiện.

### Cổng F — Chốt giá trị và settlement

1. Lấy chi tiết ghi Nợ chi phí của MO-06 theo vật tư, công, chi phí chung và làm lại.
2. Đối chiếu giá trị Có lệnh từ nhập 95 bộ theo giá chuẩn.
3. Giải thích số dư còn lại trước settlement.
4. Kiểm tra lệnh không còn nghiệp vụ cần xử lý và trạng thái phù hợp quy trình đóng lệnh của hệ thống.
5. Kiểm tra quy tắc, đối tượng nhận và kỳ settlement đã phê duyệt.
6. Thực hiện mô phỏng nếu quy trình hỗ trợ, xử lý thông báo rồi mới ghi nhận trong môi trường thử.
7. Đọc chứng từ kết quả, đối chiếu đủ chênh lệch và số dư lệnh về 0.
8. Giữ bảng tồn và giá vốn ở mức giá nhập của bài; không tự phân bổ tiếp chênh lệch.

Trong cách xử lý được SAP minh họa cho lệnh đã giao xong và định giá S, settlement có thể đưa chênh lệch đến FI và đưa số dư lệnh về 0; WIP của kỳ trước cũng cần được xử lý phù hợp. Quy trình thực tế phụ thuộc thiết lập. Đóng kỹ thuật không tự thay thế chứng từ chứng minh quyết toán của ca thử. [SAP: Performing Settlement of Final Delivered Manufacturing Orders](https://learning.sap.com/courses/cost-object-controlling-in-sap-s-4hana/performing-settlement-of-final-delivered-manufacturing-orders).

**Điều kiện đạt:** số dư lệnh hết nhưng chi phí không biến mất; chứng từ và đối tượng nhận giải thích được 525.000 đồng. Không được “đạt” bằng cách xóa một khoản chi phí đã phát sinh hợp lệ.

## 6. Bài thực hành: tự lập biên bản trước khi xem đáp số

Dùng dữ kiện tại mục 3 và một bản sao dữ liệu thử. Chưa điền kết quả từ mục tự đối chiếu.

### 6.1. Phiếu đối chiếu lượng

Điền các ô trống và gắn chứng từ:

| Chỉ tiêu | Tự tính | Chứng từ/báo cáo |
|---|---:|---|
| Thân đã cấp | … | … |
| Thân còn kho | … | … |
| Vòng G1 đã cấp ban đầu | … | … |
| Vòng G1 cấp làm lại | … | … |
| Tổng vòng đã xuất | … | … |
| Vòng G1 còn kho | … | … |
| Vòng nằm trên sản phẩm tốt | … | … |
| Vòng nằm trên sản phẩm loại | … | … |
| Vòng tháo bỏ khi làm lại | … | … |
| Sản phẩm đạt sau tái kiểm | … | … |
| Tổng thành phẩm tốt | … | … |
| Tổng sản phẩm loại | … | … |
| Thành phẩm còn theo từng lô | … | … |

Giải thích vì sao “6 vòng tháo bỏ” không được cộng thêm vào tồn vật tư. Nếu hệ thống có quy trình thu hồi phế, phải đối chiếu nghiệp vụ riêng; ca chính không cung cấp giao dịch nhập lại nguyên liệu sử dụng được.

### 6.2. Phiếu đối chiếu giá trị

Tự lập các phép tính:

- Chi phí thân.
- Chi phí toàn bộ vòng G1 đã dùng.
- Chi phí công ban đầu, công làm lại và chi phí chung.
- Tổng chi phí MO-06.
- Giá trị nhập 95 bộ.
- Chênh lệch trước settlement.
- Giá trị 30 bộ đã xuất theo giá chuẩn.
- Giá trị 65 bộ còn kho theo giá chuẩn.
- Số dư lệnh sau settlement và giá trị chuyển đi.

Đối với 15/06, viết riêng hai dòng: **giá trị giản lược của 6 bộ dở dang theo đề** và **WIP kế toán đọc từ hệ thống**. Không tự buộc chúng bằng nhau.

### 6.3. Phiếu kiểm tra chất lượng và truy xuất

Chứng minh được:

1. Nguồn tạo TP-14 khác nguồn tạo TP-16 ở bước nào.
2. Tại sao 30 bộ PX-06 không thuộc TP-16.
3. Sau làm lại 16/06, 6 bộ vẫn chưa được ghi là thành phẩm tốt bổ sung.
4. Phiếu kiểm nào chấp nhận 5 bộ và hồ sơ nào theo dõi 1 bộ bị loại.
5. Các loại tồn cho phép hoặc ngăn xuất hàng trong cấu hình thử.

Không ghi “QM đạt” khi chỉ có ảnh danh sách lệnh sản xuất.

### 6.4. Bộ ca sai lệch phải thử riêng

| Mã thử | Đầu vào gây sai lệch | Điều cần quan sát |
|---|---|---|
| NM-NEG-01 | Sau 15/06 thử đổi thành phần MO-06 sang B2/G2 mà không có phê duyệt sửa lệnh phù hợp | Quyền và kiểm soát thay đổi không cho lặng lẽ thay nội dung đã được duyệt; nếu hệ thống cho sửa phải lưu yêu cầu sửa, phê duyệt và dấu vết, ca chuẩn không bị đổi |
| NM-NEG-02 | Phát lại CF-16 với cùng tham chiếu | Không tăng công làm lại, số vòng cấp hoặc sản lượng |
| NM-NEG-03 | Ghi nhập kho thêm 6 bộ ngay khi CF-16 đến, trước tái kiểm | Quy trình nghiệp vụ không chấp nhận xem hàng chờ tái kiểm là hàng tốt có thể xuất |
| NM-NEG-04 | Phát lại xác nhận PK-06 lúc 09:16 | Không lấy hoặc xuất thêm 30 bộ |
| NM-NEG-05 | Đưa chi phí PM-22 vào MO-06 | Đối chiếu đối tượng tập hợp phát hiện khoản ngoài ca chính |
| NM-NEG-06 | Chỉ có 190 vòng G1 khi phát hành trên bản sao thiếu vật tư | Nhận diện thiếu cho kế hoạch ban đầu và kế hoạch bổ sung cho làm lại |
| NM-NEG-07 | Giữ lệnh còn số dư nhưng đánh dấu hồ sơ đã quyết toán | Người nghiệm thu từ chối do thiếu kết quả settlement hợp lệ |
| NM-NEG-08 | Xuất 5 TP-16 và 25 TP-14 nhưng chỉ kiểm tổng 30 | Đối chiếu theo lô phát hiện xuất sai nguồn, dù tồn tổng vẫn có thể khớp |

Các mã NM-NEG là nhãn quản lý bài thử, không phải số chứng từ SAP có sẵn. “Đạt ca âm” nghĩa là kiểm soát phát hiện hoặc ngăn sai lệch theo thiết kế đã duyệt; không khẳng định SAP mặc định tự chặn mọi tình huống trong bảng.

## 7. Tự đối chiếu sau khi hoàn thành bài

### 7.1. Cân bằng vật tư

**Thân:**

```text
Tồn đầu 105 − cấp 100 = tồn cuối 5 thân
100 thân đã cấp = 95 trên bộ tốt + 5 trên bộ loại
```

**Vòng G1:**

```text
Tổng xuất = 200 + 6 = 206 vòng
Tồn cuối = 220 − 206 = 14 vòng

206 vòng =
  190 trên 95 bộ tốt
+  10 trên 5 bộ loại
+   6 vòng tháo bỏ khi làm lại
```

Mỗi bộ làm lại thay **một** vòng, không phải thay cả hai vòng. Do đó không dùng 12 vòng làm lại. Vòng tháo bỏ đã nằm trong lượng xuất ban đầu; việc phân tích nó là giải thích đầu ra của vật tư đã dùng, không phải một lần xuất bổ sung khác.

Trên bản sao thiếu vật tư:

```text
Có sẵn 190; nhu cầu ban đầu 200 → thiếu 10
Cả ca cần 206 → phải bổ sung 16 trước khi cấp phát đủ
Tồn cuối bản sao = 190 + 16 − 206 = 0
```

Không dùng tồn cuối 0 của bản sao để thay tồn cuối 14 của ca chính.

### 7.2. Cân bằng sản lượng và tồn thành phẩm

```text
Sau kiểm tra đầu: 90 đạt + 6 chờ làm lại + 4 loại = 100
Sau tái kiểm:     90 đạt + 5 đạt thêm + 4 loại + 1 loại thêm = 100

Thành phẩm tốt = 90 + 5 = 95
Phế phẩm        = 4 + 1 = 5
Dở dang cuối    = 0

Nhập kho        = 95
Xuất PX-06      = 30
Tồn thành phẩm  = 65
```

Chi tiết cuối ca:

| Lô thành phẩm | Nhập | Xuất theo PX-06 | Còn kho |
|---|---:|---:|---:|
| TP-14 | 90 | 30 | 60 |
| TP-16 | 5 | 0 | 5 |
| Tổng | 95 | 30 | 65 |

Tỷ lệ tốt cuối cùng là **95%** của 100 bộ ban đầu. Tỷ lệ đạt lần đầu là **90%**. Không thay mẫu số bằng 106 chỉ vì có 6 lượt làm lại.

Nếu dùng phép khoanh vùng lỗi G-16 trên bản sao, nhóm cần theo dõi là 5 bộ tốt còn kho và 1 bộ loại sau làm lại; 30 bộ đã xuất không thuộc TP-16. Đây là kiểm tra truy xuất, không tự tạo nghiệp vụ thu hồi hoặc trả hàng làm thay đổi ca chính.

### 7.3. Cân bằng chi phí của lệnh

| Khoản mục | Cách tính | Giá trị, đồng |
|---|---|---:|
| Thân | 100 × 50.000 | 5.000.000 |
| Vòng G1 | 206 × 5.000 | 1.030.000 |
| Công ban đầu | Theo dữ kiện | 1.000.000 |
| Chi phí chung | Theo dữ kiện | 500.000 |
| Công làm lại | Ghi một lần CF-16 | 120.000 |
| **Tổng chi phí MO-06** | | **7.650.000** |

Hai cách kiểm tra tránh cộng trùng:

```text
Vật tư = 5.000.000 + 1.030.000 = 6.030.000
Công và chi phí chung = 1.000.000 + 500.000 + 120.000 = 1.620.000
Tổng = 6.030.000 + 1.620.000 = 7.650.000
```

Hoặc tách theo giai đoạn:

```text
Ban đầu: 5.000.000 + 1.000.000 + 1.000.000 + 500.000 = 7.500.000
Bổ sung: 6 × 5.000 + 120.000 = 150.000
Cả lệnh: 7.500.000 + 150.000 = 7.650.000
```

Không cộng thêm 150.000 lần nữa khi nó đã nằm trong tổng chi tiết. Không cộng thêm 360.000 dở dang ở 15/06 vì đó là phân tích một phần chi phí đã có. Không cộng 700.000 bảo trì PM-22.

### 7.4. WIP ở mốc 15/06: hai khái niệm khác nhau

Theo giả định riêng của đề:

```text
Giá vật tư mỗi bộ = 50.000 + 2 × 5.000 = 60.000 đồng
Phần dở dang giản lược = 6 × 60.000 = 360.000 đồng
```

Con số này chỉ định giá vật tư của **6 bộ chờ làm lại** cho mục đích tự đối chiếu. Nó không đại diện toàn bộ số dư kế toán của lệnh ở thời điểm đó. 90 bộ đã hoàn tất còn chờ nhập kho phải được theo dõi riêng; chưa có căn cứ để coi chúng đã tạo khoản Có nhập kho.

Khi đọc WIP trên SAP, cần ghi trạng thái lệnh, chi phí đã ghi, lượng/giá trị nhập kho đã ghi và phương pháp được cấu hình. Trong Product Cost by Order, SAP mô tả ảnh hưởng của trạng thái lệnh và số dư chi phí đến WIP/chênh lệch. Vì vậy báo cáo khác 360.000 không tự động là lỗi; trước tiên phải đối chiếu định nghĩa và phạm vi. [SAP: Outlining Cost Object Controlling](https://learning.sap.com/courses/cost-object-controlling-in-sap-s-4hana/outlining-cost-object-controlling).

Tới cuối ca, không còn sản phẩm dở dang theo dữ kiện. Hồ sơ quyết toán không được tiếp tục treo 360.000 như một khoản phát sinh độc lập.

### 7.5. Nhập kho, giá vốn và chênh lệch

```text
Giá trị nhập kho = 95 × 75.000 = 7.125.000
Chênh lệch bất lợi = 7.650.000 − 7.125.000 = 525.000

Tồn thành phẩm = 65 × 75.000 = 4.875.000
Giá vốn 30 bộ xuất = 30 × 75.000 = 2.250.000

4.875.000 + 2.250.000 = 7.125.000
```

Đây là giá vốn và tồn kho **trước phân bổ tiếp chênh lệch**. Không lấy 7.650.000 chia 95 rồi dùng đơn giá đó thay 75.000 ở báo cáo ca chính.

Ở mức cầu nối giá trị, không phải sơ đồ định khoản bắt buộc cho mọi cấu hình:

```text
Chi phí MO-06                               7.650.000
= Giá trị đã nhập theo giá chuẩn             7.125.000
+ Chênh lệch cần xử lý                         525.000
```

Không thể kết luận toàn bộ 525.000 là chi phí làm lại: riêng phần bổ sung vật tư và công làm lại chỉ có 150.000. Việc chia chênh lệch thành từng loại variance của SAP cần cơ sở giá thành mục tiêu và cấu hình tương ứng; dữ kiện của bài không đủ để tự bịa bảng variance category.

### 7.6. Sau phép thử settlement

| Chỉ tiêu | Trước settlement | Sau settlement mẫu |
|---|---:|---:|
| Chi phí phát sinh dùng để đối chiếu | 7.650.000 | Vẫn có lịch sử 7.650.000 |
| Giá trị nhập kho theo chuẩn | 7.125.000 | 7.125.000 |
| Chênh lệch đã chuyển theo phép thử | 0 | 525.000 |
| Số dư lệnh cần giải thích | 525.000 | 0 |

Cần lưu được chứng từ chuyển 525.000 và đối tượng nhận đã được duyệt. Không chỉ chụp số dư 0: số dư đó cũng có thể xuất hiện nếu một chi phí bị đảo sai hoặc chưa được ghi.

Sau bước này, vẫn kiểm tra tồn 4.875.000 và giá vốn 2.250.000 theo giá nhập của đề. Nếu hệ thống chạy một bước phân bổ giá thành thực tế tiếp theo, phải mở báo cáo riêng và giải thích tác động mới, không trộn nó vào số kiểm soát trước phân bổ của bài.

### 7.7. Tốc độ tác vụ kho không phải sản lượng nhà máy

```text
IN-06: 95 / 0,5 giờ = 190 bộ/giờ
PK-06: 30 / 0,25 giờ = 120 bộ/giờ
GI-06: 30 / (10/60 giờ) = 180 bộ/giờ
```

Mỗi tốc độ dùng thời gian thực hiện riêng. Không lấy 95 + 30 + 30 = 155 làm sản lượng sản xuất, không cộng ba tốc độ để nói năng suất nhà máy, và không tính bản lặp PK-06 thêm một lần.

## 8. Khi số không khớp: khoanh vùng thay vì sửa tổng

| Dấu hiệu | Kiểm tra đầu tiên |
|---|---|
| Vòng xuất thành 212 thay vì 206 | Phiếu cấp riêng và backflush/CF-16 có cùng ghi 6 vòng hay không |
| Công làm lại thành 240.000 | CF-16 có hai chứng từ kinh tế hay không |
| Thành phẩm tốt thành 101 | Có coi 6 bộ đang làm lại là sản lượng nhập thêm ngoài 95 hay không |
| Tổng đầu ra thành 106 | Có cộng lượt xử lý rework vào số bộ vật lý hay không |
| Tồn cuối thành 35 | Bản lặp PK-06 hoặc PX-06 có làm xuất thêm 30 hay không |
| Tồn tổng 65 nhưng TP-16 thiếu | Có xuất sai nguồn lô dù tổng lượng khớp hay không |
| Chi phí thành 8.350.000 | Có cộng khoản 700.000 của PM-22 vào MO-06 hay không |
| Chi phí tăng thêm 360.000 | Có coi WIP giản lược là khoản chi phí mới hay không |
| Số dư trước settlement không phải 525.000 | Kiểm tra chi phí, giá nhập, lượng nhập, ghi trùng và phạm vi bộ lọc |
| Số dư sau settlement vẫn còn | Kiểm tra kỳ, trạng thái xử lý, đối tượng nhận, thông báo lỗi và chi phí đến sau |
| Tổng khớp nhưng log thiếu tham chiếu | Chưa đủ chứng cứ chống trùng hoặc truy xuất, chưa nghiệm thu |

Nếu phải sửa giao dịch sai, dùng quy trình đảo và ghi lại có tham chiếu được phép trong hệ thống thử. Giữ chứng từ gốc, lý do, chứng từ đảo và bản đúng. Không xóa log hoặc sửa thẳng số liệu sổ để che sai lệch.

Nếu phát sinh một chi phí mới hợp lệ sau settlement, cần đánh giá và xử lý lại theo quy trình. Kết quả 0 tại một thời điểm không bảo đảm lệnh sẽ mãi không có biến động.

## 9. Bộ hồ sơ bàn giao và quyết định nghiệm thu

Hồ sơ tối thiểu gồm:

1. Phiếu môi trường, phương pháp định giá, biến thể QM và cách settlement.
2. Bằng chứng MO-06 giữ B1 và EC-06; đối chứng MO-07 lưu riêng.
3. Danh sách cấp phát thân, vòng G-14 và G-16.
4. Hồ sơ 90/6/4, làm lại, tái kiểm 5/1 và xử lý phế.
5. Log CF-16 hai lần tiếp nhận, liên kết chỉ một kết quả kinh tế.
6. Danh sách nhập 95, xuất PX-06 30 và tồn chi tiết TP-14/TP-16.
7. Đối chiếu PK-06 gửi lại không làm tăng lượng.
8. Bảng chi phí 7.650.000, nhập 7.125.000 và chênh lệch 525.000.
9. Chứng từ settlement và đối tượng nhận đã duyệt; số dư lệnh sau xử lý.
10. Kết quả từng ca sai lệch, người kiểm tra, thời điểm và vấn đề còn mở.

**Đạt:** mọi cầu nối lượng và giá trị khớp; không còn lỗi nghiêm trọng về phát sinh trùng, hàng chưa đạt được xuất, sai phiên bản hoặc mất dấu vết chứng từ. Người có thẩm quyền của PP, QM, kho và CO/FI xác nhận phần trách nhiệm của mình.

**Chưa đạt:** tổng khớp nhưng nguồn lô sai, thiếu chứng từ, dùng sai phương pháp WIP, ghép ca độc lập hoặc chưa chứng minh xử lý bản lặp.

**Chưa chạy:** chỉ mới có kế hoạch, bảng tính hoặc mô phỏng trên giấy. Ghi rõ trạng thái này, không đổi thành “đã nghiệm thu SAP”.

Mẫu kết luận sau khi người học thực sự thực hiện:

> Ca thử: MO-06/NM01, kỳ 06/2026. Phạm vi: ca chính, không gộp các nhánh độc lập. Kết quả đối chiếu lượng: […]. Kết quả chi phí, nhập kho và settlement: […]. Bằng chứng: […]. Các lỗi còn mở: […]. Quyết định và người duyệt: […]. Thời điểm chốt: […].

## 10. Điểm cần nhớ

Nghiệm thu nhà máy là kiểm tra một chuỗi bằng chứng liên tục, không phải kiểm tra riêng màn hình PP, QM hay CO. Với NM-06, các số kiểm soát cuối là:

- **100 bộ xử lý = 95 tốt + 5 loại; dở dang cuối bằng 0.**
- **206 vòng đã xuất = 190 trên hàng tốt + 10 trên hàng loại + 6 tháo bỏ.**
- **Tồn vật tư: 5 thân, 14 vòng; tồn thành phẩm: 65 bộ.**
- **Chi phí 7.650.000 = nhập kho 7.125.000 + chênh lệch 525.000.**
- **Tồn thành phẩm 4.875.000 + giá vốn 2.250.000 = giá trị nhập 7.125.000.**
- **Settlement chuyển đủ 525.000 sang đối tượng đã duyệt; số dư MO-06 về 0.**

Tính đúng là cần thiết. Giữ đúng lô, đúng thời điểm, đúng trạng thái và chỉ ghi nhận một lần mới làm cho kết quả đó đủ tin cậy để bàn giao.
